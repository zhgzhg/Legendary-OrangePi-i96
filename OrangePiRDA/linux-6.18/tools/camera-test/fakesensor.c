// SPDX-License-Identifier: GPL-2.0-only
/* Test only: a sensor without hardware, which offers one format and any size */
#include <linux/clk.h>
#include <linux/module.h>
#include <linux/platform_device.h>
#include <linux/slab.h>
#include <media/v4l2-async.h>
#include <media/v4l2-subdev.h>
static uint code = MEDIA_BUS_FMT_YUYV8_2X8;
module_param(code, uint, 0644);
static ulong rate;
module_param(rate, ulong, 0644);
static int fail;
module_param(fail, int, 0644);
struct fs {
	struct v4l2_subdev sd;
	struct media_pad pad;
	struct clk *clk;
};
static int fs_code(struct v4l2_subdev *sd, struct v4l2_subdev_state *s,
		   struct v4l2_subdev_mbus_code_enum *c)
{
	if (c->index)
		return -EINVAL;
	c->code = code;
	return 0;
}
static int fs_set(struct v4l2_subdev *sd, struct v4l2_subdev_state *s,
		  struct v4l2_subdev_format *f)
{
	f->format.code = code;
	f->format.field = V4L2_FIELD_NONE;
	f->format.colorspace = V4L2_COLORSPACE_SRGB;
	f->format.width = clamp(f->format.width, 1u, 2048u);
	f->format.height = clamp(f->format.height, 1u, 2048u);
	*v4l2_subdev_state_get_format(s, 0) = f->format;
	return 0;
}
static int fs_init(struct v4l2_subdev *sd, struct v4l2_subdev_state *s)
{
	struct v4l2_subdev_format f = { .format = { .width = 160,
						    .height = 120 } };
	return fs_set(sd, s, &f);
}
static int fs_stream(struct v4l2_subdev *sd, int on)
{
	return on && fail ? -EIO : 0;
}
static const struct v4l2_subdev_pad_ops pops = { .enum_mbus_code = fs_code,
						 .get_fmt = v4l2_subdev_get_fmt,
						 .set_fmt = fs_set };
static const struct v4l2_subdev_video_ops vops = { .s_stream = fs_stream };
static const struct v4l2_subdev_ops ops = { .pad = &pops, .video = &vops };
static const struct v4l2_subdev_internal_ops iops = { .init_state = fs_init };
static int fs_probe(struct platform_device *pd)
{
	struct fs *f = devm_kzalloc(&pd->dev, sizeof(*f), GFP_KERNEL);
	int ret;
	if (!f)
		return -ENOMEM;
	f->clk = devm_clk_get(&pd->dev, NULL);
	if (IS_ERR(f->clk))
		return PTR_ERR(f->clk);
	if (rate)
		clk_set_rate(f->clk, rate);
	pr_info("fakesensor: clock %lu Hz\n", clk_get_rate(f->clk));
	ret = clk_prepare_enable(f->clk);
	if (ret)
		return ret;
	v4l2_subdev_init(&f->sd, &ops);
	f->sd.internal_ops = &iops;
	f->sd.dev = &pd->dev;
	f->sd.owner = THIS_MODULE;
	strscpy(f->sd.name, "fakesensor", sizeof(f->sd.name));
	f->sd.entity.function = MEDIA_ENT_F_CAM_SENSOR;
	f->pad.flags = MEDIA_PAD_FL_SOURCE;
	platform_set_drvdata(pd, f);
	ret = media_entity_pads_init(&f->sd.entity, 1, &f->pad);
	if (!ret)
		ret = v4l2_subdev_init_finalize(&f->sd);
	if (!ret)
		ret = v4l2_async_register_subdev(&f->sd);
	if (ret)
		clk_disable_unprepare(f->clk);
	return ret;
}
static void fs_remove(struct platform_device *pd)
{
	struct fs *f = platform_get_drvdata(pd);
	v4l2_async_unregister_subdev(&f->sd);
	v4l2_subdev_cleanup(&f->sd);
	media_entity_cleanup(&f->sd.entity);
	clk_disable_unprepare(f->clk);
}
static const struct of_device_id ids[] = { { .compatible = "i96-test,sensor" },
					   {} };
MODULE_DEVICE_TABLE(of, ids);
static struct platform_driver drv = { .probe = fs_probe,
				      .remove = fs_remove,
				      .driver = { .name = "fakesensor",
						  .of_match_table = ids } };
module_platform_driver(drv);
MODULE_DESCRIPTION("Test only");
MODULE_LICENSE("GPL");
