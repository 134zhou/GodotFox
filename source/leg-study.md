# 年糕狐腿足造型研究

以 1024 × 1536 正面定稿为机位，髋、膝、踝、前脚掌沿用骨架已有坐标。侧面和斜视用于理解转折，在正面图里用明暗交代。原始设计见 [白模 SVG](mannequin.svg)，可编辑参数见 [腿足绘制模块](../tools/leg_study.py)。

| 观察角度 | 参考 | 绘制处理 |
| --- | --- | --- |
| 正面 | [いちあっぷ 脚と足の描き方](https://ichi-up.net/2016/078) | 对照髋到膝内侧、胫骨到内踝的走向。大腿缓收，外侧小腿高点略高于内侧，再顺胫骨向下收束。 |
| 侧面 | [Proko 腿骨结构](https://www.proko.com/course-lesson/how-to-draw-legs-bone-anatomy-for-artists/) | 用髌骨前突与膝下凹面区分膝盖和小腿，踝后保留跟腱收窄。 |
| 斜侧面 | [Proko 足部素描](https://www.proko.com/course-lesson/how-to-draw-feet) | 将后跟、足弓、前掌分体观察，足背高面偏向内侧，趾根呈弧形。脚跟和足弓在正面有遮挡，通过两侧轮廓和背光面提示。 |
| 屈膝 | [POSEMANIACS 腿部姿态](https://www.posemaniacs.com/es/articles/magic-drawing-movement-and-emotion-04) | 保留少女体态的柔和外形。屈膝时检查髌骨是否仍处于大腿与小腿的交接面，检查踝部和前掌是否随腿长投影连续变化。 |

## 白模试稿

轮廓使用左右镜像的贝塞尔路径。大腿、髌骨、小腿、踝骨、足背、足趾各有单独的 SVG 组。反射光和局部暗面裁在轮廓内，左右光源都从画面左上方照入。肤色版复用轮廓，材质单独着色。

[鞋袜试穿](../docs/feet.png)
