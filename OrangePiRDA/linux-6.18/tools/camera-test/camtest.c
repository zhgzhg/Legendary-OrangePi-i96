// SPDX-License-Identifier: GPL-2.0-only
/*
 * Tests the camera port of the RDA8810PL without a camera.
 *
 * camtest play [name=value ...]	sends pictures on the pins of the port
 * camtest cap [name=value ...]		records from /dev/videoN and checks them
 *
 * Both:  w, h, bpp (bytes per pixel), n (pictures), fmt (0 YUYV, 1 RGB565, 2 GREY)
 * play:  order (of the bytes, see pattern.h), blank (pause in us), first (number
 *        of the first picture), short/long (this picture lacks or has more lines),
 *        lines (how many), vlow, hlow, pfall (inverted signals), cut (the camera
 *        is unplugged in this picture), keep (the pins stay outputs at the end)
 * cap:   dev (N), bufs, timeout (ms), hold (ms per picture), restart (times),
 *        rnd (starts after a random time up to this, in us), rd (uses read()),
 *        q (prints only damaged pictures)
 */
#include <errno.h>
#include <fcntl.h>
#include <poll.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/mman.h>
#include <time.h>
#include <unistd.h>
#include <linux/videodev2.h>
#include "pattern.h"
static long opt(int c, char **v, const char *name, long def)
{
	size_t n = strlen(name);
	for (int i = 2; i < c; i++)	/* the last one counts */
		if (!strncmp(v[i], name, n) && v[i][n] == '=')
			def = strtol(v[i] + n + 1, 0, 0);
	return def;
}
static double now(void)
{
	struct timespec t;
	clock_gettime(CLOCK_MONOTONIC, &t);
	return t.tv_sec + t.tv_nsec / 1e9;
}
#define V (1u << 13)
#define H (1u << 14)
#define P (1u << 15)
static int play(int c, char **v)
{
	int w = opt(c, v, "w", 160), h = opt(c, v, "h", 120),
	    bpp = opt(c, v, "bpp", 2), n = opt(c, v, "n", 5);
	int fmt = opt(c, v, "fmt", 0), order = opt(c, v, "order", 0),
	    blank = opt(c, v, "blank", 2000);
	int shortf = opt(c, v, "short", -1), longf = opt(c, v, "long", -1),
	    lines = opt(c, v, "lines", 3);
	int vl = opt(c, v, "vlow", 0), hl = opt(c, v, "hlow", 0),
	    pf = opt(c, v, "pfall", 0), keep = opt(c, v, "keep", 0);
	int first = opt(c, v, "first", 0), cut = opt(c, v, "cut", -1);
	int fd = open("/dev/mem", O_RDWR | O_SYNC);
	volatile uint32_t *g = mmap(0, 4096, PROT_READ | PROT_WRITE, MAP_SHARED,
				    fd, 0x20931000);
	volatile uint32_t *set = g + 4, *clr = g + 5;
	size_t size = (size_t)w * h * bpp;
	unsigned char *wire = malloc(size);
	uint32_t on = V | H | P | 0xff0000;
	if (g == MAP_FAILED) {
		perror("mem");
		return 1;
	}
	*(vl ? set : clr) = V;
	*(hl ? set : clr) = H;
	*(pf ? set : clr) = P;
	g[1] = on; /* outputs */
#define CLKS(k)                         \
	for (int q = 0; q < (k); q++) { \
		*(pf ? clr : set) = P;  \
		*(pf ? set : clr) = P;  \
	}
	double t0 = now();
	for (int f = first; f < first + n; f++) {
		int nl = h + (f == longf ? lines : f == shortf ? -lines : 0);
		for (size_t i = 0; i < size; i++)
			wire[i] = pat_mem(fmt, (i & ~3u) | orders[order][i & 3],
					  f);
		CLKS(8);
		*(vl ? clr : set) = V;
		CLKS(16);
		for (int y = 0; y < nl; y++) {
			const unsigned char *b =
				wire + (size_t)(y % h) * w * bpp;
			*(hl ? clr : set) = H;
			if (pf)
				for (int x = 0; x < w * bpp; x++) {
					uint32_t d = b[x];
					*set = P;
					*clr = (~d & 0xff) << 16;
					*set = d << 16;
					*clr = P;
				}
			else
				for (int x = 0; x < w * bpp; x++) {
					uint32_t d = b[x];
					*clr = P | (~d & 0xff) << 16;
					*set = d << 16;
					*set = P;
				}
			*(pf ? set : clr) = P;
			*(hl ? set : clr) = H;
			CLKS(8);
			if (cut == f && y == h / 2) {
				printf("unplugged in frame %d\n", f);
				goto out;
			}
		}
		CLKS(8);
		*(vl ? set : clr) = V;
		CLKS(8);
		if (blank)
			usleep(blank);
	}
out:
	printf("played %d pictures of %zu bytes in %.2f s, from %.3f\n", n,
	       size, now() - t0, t0);
	if (!keep)
		g[2] = on; /* inputs */
	return 0;
}
static int xioctl(int fd, unsigned long r, void *a, const char *what)
{
	int ret;
	do
		ret = ioctl(fd, r, a);
	while (ret < 0 && errno == EINTR);
	if (ret < 0 && what)
		printf("%s: %s\n", what, strerror(errno));
	return ret;
}
static int cap(int c, char **v)
{
	int w = opt(c, v, "w", 160), h = opt(c, v, "h", 120),
	    bpp = opt(c, v, "bpp", 2), n = opt(c, v, "n", 5);
	int fmt = opt(c, v, "fmt", 0), nb = opt(c, v, "bufs", 4),
	    tmo = opt(c, v, "timeout", 3000), hold = opt(c, v, "hold", 0);
	int restart = opt(c, v, "restart", 0), quiet = opt(c, v, "q", 0),
	    rnd = opt(c, v, "rnd", 0);
	long wait_us = 0;
	double tstart = now();
	static const uint32_t cc[] = { V4L2_PIX_FMT_YUYV, V4L2_PIX_FMT_RGB565,
				       V4L2_PIX_FMT_GREY };
	char dev[32];
	snprintf(dev, sizeof dev, "/dev/video%ld", opt(c, v, "dev", 0));
	int fd = open(dev, O_RDWR | O_NONBLOCK), bad = 0, good = 0, err = 0;
	struct v4l2_format f = { .type = V4L2_BUF_TYPE_VIDEO_CAPTURE };
	struct v4l2_requestbuffers rb = { .count = nb,
					  .type = f.type,
					  .memory = V4L2_MEMORY_MMAP };
	unsigned char *m[32];
	int type = f.type;
	if (fd < 0) {
		perror(dev);
		return 1;
	}
	f.fmt.pix.width = w;
	f.fmt.pix.height = h;
	f.fmt.pix.pixelformat = cc[fmt];
	f.fmt.pix.field = V4L2_FIELD_ANY;
	if (xioctl(fd, VIDIOC_S_FMT, &f, "S_FMT"))
		return 1;
	size_t size = f.fmt.pix.sizeimage;
	printf("format %dx%d %.4s line %u size %zu\n", f.fmt.pix.width,
	       f.fmt.pix.height, (char *)&f.fmt.pix.pixelformat,
	       f.fmt.pix.bytesperline, size);
	if ((int)f.fmt.pix.width != w || (int)f.fmt.pix.height != h ||
	    f.fmt.pix.pixelformat != cc[fmt] || size != (size_t)w * h * bpp) {
		printf("NOT what was asked for\n");
		return 1;
	}
	if (opt(c, v, "rd", 0)) { /* read() instead of buffers */
		unsigned char *r = malloc(size);
		for (int k = 0; k < n; k++) {
			struct pollfd p = { fd, POLLIN, 0 };
			if (!k) {
				ssize_t x = read(fd, r, size);
				printf("first read: %s\nstreaming\n",
				       x < 0 ? strerror(errno) : "data");
			}
			if (poll(&p, 1, tmo) <= 0) {
				printf("no picture within %d ms\n", tmo);
				break;
			}
			ssize_t x = read(fd, r, size);
			size_t wrong = 0;
			for (size_t i = 0; i < size; i++)
				wrong += r[i] != pat_mem(fmt, i, r[0]);
			printf("  read %zd, frame %u, %zu wrong bytes\n", x,
			       r[0], wrong);
		}
		return 0;
	}
	if (xioctl(fd, VIDIOC_REQBUFS, &rb, "REQBUFS"))
		return 1;
	if ((int)rb.count != nb)
		printf("got %d buffers\n", rb.count);
	for (unsigned i = 0; i < rb.count; i++) {
		struct v4l2_buffer b = { .type = type,
					 .memory = V4L2_MEMORY_MMAP,
					 .index = i };
		xioctl(fd, VIDIOC_QUERYBUF, &b, "QUERYBUF");
		m[i] = mmap(0, b.length, PROT_READ | PROT_WRITE, MAP_SHARED, fd,
			    b.m.offset);
		if (m[i] == MAP_FAILED) {
			perror("mmap");
			return 1;
		}
	}
	unsigned char *copy = malloc(size);
	for (int round = 0; round <= restart; round++) {
		for (unsigned i = 0; i < rb.count; i++) {
			struct v4l2_buffer b = { .type = type,
						 .memory = V4L2_MEMORY_MMAP,
						 .index = i };
			memset(m[i], 0xee, size);
			if (xioctl(fd, VIDIOC_QBUF, &b, "QBUF"))
				return 1;
		}
		if (rnd)
			usleep(wait_us = rand() % rnd);
		double ton = now();
		if (xioctl(fd, VIDIOC_STREAMON, &type, "STREAMON"))
			return 1;
		if (now() - ton > .05)
			printf("STREAMON took %.0f ms\n", (now() - ton) * 1e3);
		if (!rnd)
			printf("streaming (%.0f ms after the start) at %.3f\n",
			       (now() - tstart) * 1e3, now());
		fflush(stdout);
		double last = 0;
		int seq = -1;
		for (int k = 0; k < n; k++) {
			struct pollfd p = { fd, POLLIN, 0 };
			struct v4l2_buffer b = { .type = type,
						 .memory = V4L2_MEMORY_MMAP };
			int r = poll(&p, 1, tmo);
			if (r <= 0) {
				int mf = open("/dev/mem", O_RDONLY | O_SYNC);
				volatile uint32_t *cam = mmap(0, 4096,
							      PROT_READ,
							      MAP_SHARED, mf,
							      0x20000000),
						  *g = mmap(0, 4096, PROT_READ,
							    MAP_SHARED, mf,
							    0x20931000);
				printf("at %.3f no picture within %d ms, started after %ld us, ctrl %x status %x mask %x cause %x/%x axi %x addr %x size %x tc %x, pins %08x\n",
				       now(), tmo, wait_us, cam[0], cam[1],
				       cam[3], cam[4], cam[5], cam[0xac / 4],
				       cam[0xb0 / 4], cam[0xb4 / 4],
				       cam[0xb8 / 4], g[3]);
				break;
			}
			if (p.revents & POLLERR && !(p.revents & POLLIN)) {
				printf("poll says error\n");
				break;
			}
			if (xioctl(fd, VIDIOC_DQBUF, &b, "DQBUF"))
				break;
			double ts =
				b.timestamp.tv_sec + b.timestamp.tv_usec / 1e6;
			memcpy(copy, m[b.index], size);
			unsigned fr = copy[0];
			size_t wrong = 0, at = 0;
			for (size_t i = 0; i < size; i++)
				if (copy[i] != pat_mem(fmt, i, fr)) {
					if (!wrong++)
						at = i;
				}
			int e = !!(b.flags & V4L2_BUF_FLAG_ERROR);
			if (!quiet || wrong || e)
				printf("  buf %d seq %u frame %u used %u %s %s",
				       b.index, b.sequence, fr, b.bytesused,
				       e ? "ERROR-flag" : "ok-flag",
				       wrong ? "" : "all bytes right");
			if (wrong)
				printf("%zu wrong bytes from %zu: %02x instead of %02x",
				       wrong, at, copy[at],
				       pat_mem(fmt, at, fr));
			if ((!quiet || wrong || e))
				printf("  +%.1f ms%s\n",
				       last ? (ts - last) * 1e3 : 0.,
				       (int)b.sequence != seq + 1 ?
					       "  (sequence jumps)" :
					       "");
			seq = b.sequence;
			last = ts;
			if (e)
				err++;
			else if (wrong)
				bad++;
			else
				good++;
			if (hold)
				usleep(hold * 1000);
			memset(m[b.index], 0xee, size);
			if (xioctl(fd, VIDIOC_QBUF, &b, "QBUF"))
				break;
		}
		double t = now();
		if (xioctl(fd, VIDIOC_STREAMOFF, &type, "STREAMOFF"))
			return 1;
		if (now() - t > .2)
			printf("STREAMOFF took %.0f ms\n", (now() - t) * 1e3);
	}
	printf("RESULT: %d good, %d marked as errors, %d DAMAGED BUT CALLED GOOD\n",
	       good, err, bad);
	return bad != 0;
}
int main(int c, char **v)
{
	setvbuf(stdout, 0, _IOLBF, 0);
	if (c > 1 && !strcmp(v[1], "play"))
		return play(c, v);
	if (c > 1 && !strcmp(v[1], "cap"))
		return cap(c, v);
	return 2;
}
