/* The test picture: each byte tells its place in the pixel and depends on frame and position */
#define F_YUYV 0
#define F_RGB565 1
#define F_GREY 2
static inline unsigned char pat_hash(unsigned int i, unsigned int frame)
{
	unsigned int v = i * 31 + (i >> 7) * 17 + (i >> 13) * 5 + frame * 59;

	return v ^ (v >> 6);
}
/* the byte expected in memory */
static inline unsigned char pat_mem(int fmt, unsigned int i, unsigned int frame)
{
	frame &= 255;
	if (i < 8) /* the number of the frame, three times and a check */
		return i & 4 ? 0xa5 ^ frame : frame;
	if (fmt == F_YUYV)
		return (i & 3) << 6 | (pat_hash(i, frame) & 0x3f);
	if (fmt == F_RGB565)
		return (i & 1) << 7 | (pat_hash(i, frame) & 0x7f);
	return pat_hash(i, frame);
}
/* which byte in memory comes as byte k on the wires */
static const unsigned char orders[][4] = {
	{ 0, 1, 2, 3 }, /* 0 YUYV, RGB565 LE, GREY */
	{ 0, 3, 2, 1 }, /* 1 YVYU */
	{ 1, 0, 3, 2 }, /* 2 UYVY, RGB565 BE */
	{ 3, 0, 1, 2 }, /* 3 VYUY */
};
