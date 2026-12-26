"""Build the Artilus close-looking scan exhibition from local digital images.

The local files are moderate-resolution reproductions, not museum raw scans.
This script therefore states the real source pixel size and produces honest
3x Lanczos detail crops (with light unsharp masking) for close-looking study.
It writes the JPEG crops under Portal/frontend/public/artilus/scans/ and the
curated bilingual exhibit metadata to Portal/backend/app/data/scan.json.

Usage:
  py -X utf8 Portal/scripts/artilus/build_scan_assets.py --repo D:/Code/AIforEducation
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from PIL import Image, ImageFilter

p = argparse.ArgumentParser()
p.add_argument("--repo", type=Path, required=True)
args = p.parse_args()
repo = args.repo.resolve()
portal = repo / "Portal"
paintings = portal / "frontend" / "public" / "artilus" / "paintings"
scans = portal / "frontend" / "public" / "artilus" / "scans"
scans.mkdir(parents=True, exist_ok=True)
backend_data = portal / "backend" / "app" / "data"

RIGHTS_ZH = "原作为公共领域；本地数字图像的来源及复制授权尚待核验，仅限本地项目演示。"
RIGHTS_EN = "The original artwork is public domain. The source and reproduction rights of this local digital file still require verification; local demonstration only."

GUIDE = [
    {
        "id": "composition",
        "title_zh": "先退一步：看构图",
        "title_en": "Step back: read the composition",
        "text_zh": "先看整幅画面的重心、视线和几何骨架。构图决定了眼睛先落在哪里、随后往哪里移动；细节只有放回整体关系里，才有意义。",
        "text_en": "Begin with the centre of gravity, sight lines and geometric armature. Composition decides where the eye lands first and where it travels next; details matter through their relationship to the whole.",
    },
    {
        "id": "brushwork",
        "title_zh": "再靠近：看笔触",
        "title_en": "Move closer: read the brushwork",
        "text_zh": "放大后留意笔触的方向、长度、厚薄和叠压顺序。它们是画家手部动作留下的痕迹，也解释了我们为什么能在静止的画面上感到运动。",
        "text_en": "Zoom in to follow the direction, length, thickness and layering of strokes. They preserve the painter's hand movement and explain why a still image can feel animated.",
    },
    {
        "id": "color",
        "title_zh": "比较冷暖：看色彩关系",
        "title_en": "Compare temperatures: read colour relations",
        "text_zh": "不要孤立地看某一块颜色，而是观察相邻色块之间的冷暖与明暗关系。多看一眼光源来自哪里，以及高光与阴影如何彼此支撑。",
        "text_en": "Never read a colour in isolation. Compare warm and cool neighbours, light and dark values, and ask where the light comes from and how highlights support shadows.",
    },
    {
        "id": "surface",
        "title_zh": "留意表面：读材料与时间",
        "title_en": "Notice the surface: read material and time",
        "text_zh": "放大图里的颗粒、细裂纹与模糊边缘，一部分来自原始材料与年代，一部分来自本地数字图像压缩与增强。把两者分开，是阅读高清图像时重要的一步。",
        "text_en": "Grain, fine craquelure and soft edges in an enlargement come partly from original materials and age, partly from local file compression and enhancement. Separating the two is essential when reading any enlarged image.",
    },
]


def hotspot(hid, rect, title_zh, title_en, observe_zh, observe_en, technique_zh, technique_en):
    return {
        "id": hid, "rect": rect,
        "title_zh": title_zh, "title_en": title_en,
        "observe_zh": observe_zh, "observe_en": observe_en,
        "technique_zh": technique_zh, "technique_en": technique_en,
    }


def point(title_zh, title_en, text_zh, text_en):
    return {"title_zh": title_zh, "title_en": title_en, "text_zh": text_zh, "text_en": text_en}


def vocab(term_zh, term_en, def_zh, def_en):
    return {"term_zh": term_zh, "term_en": term_en, "def_zh": def_zh, "def_en": def_en}


EXHIBITS = [
    {
        "id": "starry-night", "artwork_id": "starry-night",
        "title_zh": "星月夜", "title_en": "The Starry Night",
        "artist_zh": "文森特·梵高", "artist_en": "Vincent van Gogh", "year": "1889",
        "collection": "纽约现代艺术博物馆 MoMA",
        "image": "/artilus/paintings/starry-night.jpg",
        "lesson_zh": "天空的运动与小镇的宁静如何彼此对照？观察最亮的星、最暗的树与最深的空间层次。",
        "lesson_en": "How does the moving sky contrast with the quiet village? Compare its brightest stars, darkest trees and layered depth.",
        "hotspots": [
            hotspot("sky-vortex", [0.05, 0.04, 0.50, 0.42], "天空的旋涡与星晕", "The sky: vortex and halos",
                    "沿着蓝色笔触的弧线追踪旋涡方向，观察黄色星点周围的光晕由几圈短线组成。",
                    "Trace the arcs of blue strokes around the vortex and count the short rings of light around each yellow star.",
                    "方向明确的短笔触沿曲线排列，深浅蓝交替产生旋转感；星晕用断续亮色叠加，让光像在脉动。",
                    "Directional short strokes follow curved paths; alternating dark and light blues create rotation, while broken bright rings make the light seem to pulse."),
            hotspot("cypress", [0.25, 0.42, 0.27, 0.56], "前景的丝柏", "The foreground cypress",
                    "看这株几乎呈黑色的树如何从地面卷向天空，它的轮廓与天空旋涡有什么不同的方向感？",
                    "See how this almost-black tree twists upward from the ground. How does its direction differ from the sky's swirl?",
                    "深绿近黑的厚涂把树压成剪影；弯曲向上的笔触像火焰，把前景与天空连接成一条动势线。",
                    "Dark green-black impasto turns the tree into a silhouette; flame-like strokes connecting earth and sky form a line of movement."),
            hotspot("village", [0.40, 0.58, 0.45, 0.34], "沉睡的小镇与教堂尖顶", "The sleeping village and spire",
                    "比较屋顶的直线、教堂尖顶的垂线和天空的曲线，找出画面里最安静的区域。",
                    "Compare the straight roofs, vertical spire and curving sky. Which area feels most quiet?",
                    "小镇用较规整的几何色块与短笔触组织，与天空的自由曲线形成秩序和情绪上的对照。",
                    "The village is built from more regular geometric blocks and short strokes, contrasting with the sky's free curves in order and mood."),
        ],
        "education": {
            "overview_zh": "1889 年梵高在法国圣雷米的圣保罗疗养院创作《星月夜》，画面把周边景致、记忆与想象组织成一个夜间世界，而非对某一夜天空的定点写生。",
            "overview_en": "Painted in 1889 at the asylum of Saint-Paul in Saint-Rémy, The Starry Night combines the surrounding landscape, memory and imagination rather than recording one literal night sky.",
            "points": [
                point("构图：三条动势线", "Composition: three lines of movement", "前景丝柏向上、村庄横向铺开、天空旋涡横向流动，三条线把视线从地面带向夜空。", "The upward cypress, the horizontal village and the flowing sky carry the eye from earth into the night."),
                point("笔触：让静止产生运动", "Brushwork: motion in stillness", "短促而方向明确的笔触沿漩涡、星晕和树形排列；笔触的方向本身就是画面叙事的一部分。", "Short directional strokes follow the vortex, star halos and tree; their direction is itself part of the narrative."),
                point("色彩：蓝与黄的相互点亮", "Colour: blue and yellow lighting each other", "深蓝与钴蓝构成夜空，黄白星点、窗灯与月亮形成互补对比，让暗部仍然发光。", "Deep blues build the sky while yellow-white stars, windows and moon create complementary contrast, keeping the darkness luminous."),
            ],
            "questions_zh": [
                "用手指沿天空旋涡比划一圈：笔触是在转圈，还是沿着弧线平移？",
                "比较前景丝柏和教堂尖顶的方向：两者都在向上，但质地和节奏有什么不同？",
                "遮住所有黄色星点，画面气氛会发生什么变化？",
            ],
            "questions_en": [
                "Trace a sky vortex with your finger: do the strokes rotate or travel along arcs?",
                "Compare the cypress and the church spire: both rise, but how do their texture and rhythm differ?",
                "Cover all the yellow stars — how does the atmosphere change?",
            ],
            "vocab": [
                vocab("厚涂", "Impasto", "用较厚的颜料堆叠，使表面产生可见的肌理与高光。", "Thick paint built up so the surface shows visible texture and highlights."),
                vocab("方向性笔触", "Directional brushwork", "笔触朝向与排列共同引导视线和运动感。", "The direction and arrangement of strokes guiding the eye and a sense of movement."),
                vocab("互补对比", "Complementary contrast", "色相环上相对的两种颜色并置时产生更强的视觉张力。", "Placing opposite colours on the colour wheel side by side creates heightened visual tension."),
            ],
        },
    },
    {
        "id": "mona-lisa", "artwork_id": "mona-lisa",
        "title_zh": "蒙娜丽莎", "title_en": "Mona Lisa",
        "artist_zh": "列奥纳多·达·芬奇", "artist_en": "Leonardo da Vinci", "year": "约 1503–1519",
        "collection": "巴黎卢浮宫",
        "image": "/artilus/paintings/mona-lisa.jpg",
        "lesson_zh": "寻找视线、手势与山水远景之间的关系。人物并没有与背景分离，环境同样参与叙事。",
        "lesson_en": "Follow the gaze, hands and distant landscape. The setting is part of the portrait's story, not a separate backdrop.",
        "hotspots": [
            hotspot("face", [0.27, 0.05, 0.48, 0.36], "面容与晕涂", "The face and sfumato",
                    "放大观察眼角、嘴角与脸颊的交界：轮廓线是不是清晰的？",
                    "Zoom into the eyes, mouth corners and cheeks: are the outlines sharp?",
                    "达·芬奇用极薄的透明色层反复过渡，让边界在清晰与模糊之间消失，这种技法被称为晕涂法（sfumato）。",
                    "Leonardo built up translucent glazes so boundaries dissolve between sharp and soft — the technique known as sfumato."),
            hotspot("hands", [0.22, 0.62, 0.56, 0.28], "交叠的双手", "The folded hands",
                    "看两手如何轻轻交叠，手指的明暗如何把圆润的体积塑造出来。",
                    "See how the hands rest across each other and how light and shadow model their volume.",
                    "柔和的明暗过渡没有硬边，手部与袖口的褶皱线条引导视线在画面下半部停留。",
                    "Soft value transitions avoid hard edges; folds of the sleeve guide the eye through the lower half of the portrait."),
            hotspot("landscape", [0.02, 0.30, 0.36, 0.36], "远景山水", "The distant landscape",
                    "找一找画面里的道路、桥梁与水面：越远的山为什么越淡、越偏蓝？",
                    "Find roads, bridges and water: why do distant mountains grow paler and bluer?",
                    "空气透视用明度降低、冷暖偏移和轮廓软化来表现距离；山水并非陪衬，而是与人物形成层叠的空间呼应。",
                    "Aerial perspective uses lighter values, cooler shifts and softened edges to suggest distance; the landscape frames the sitter in layered space."),
        ],
        "education": {
            "overview_zh": "这是一幅约 1503–1519 年间创作的半身肖像。人物坐在敞开的凉廊前，身后是层层退远的山水；画面的神秘感来自表情、手势与空间处理的共同作用。",
            "overview_en": "A half-length portrait made c. 1503–1519. The sitter rests before an open loggia with layered landscape behind her; its enigma arises from expression, gesture and spatial treatment together.",
            "points": [
                point("晕涂法：没有硬边的体积", "Sfumato: volume without hard edges", "眼角、嘴角和脸颊用细腻的明暗渐变塑形，轮廓在背景与皮肤之间变得不确定。", "Subtle tonal gradations model the eyes, mouth and cheeks, leaving contours uncertain between skin and air."),
                point("金字塔构图", "Pyramidal composition", "头部居中，肩膀、手臂与双手向两侧展开，整体形成稳定的三角形结构。", "The head sits at the centre while shoulders and folded hands open outward into a stable triangle."),
                point("空气透视", "Aerial perspective", "远处山峰和水面颜色变淡、偏蓝，轮廓更软，使有限画面获得纵深。", "Far peaks and water grow paler, cooler and softer, giving the confined panel deep space."),
            ],
            "questions_zh": [
                "分别遮住人物的眼睛和嘴角，你觉得表情的神秘感还剩下多少？",
                "视线从脸部移到双手，再移到远景，画面用哪些线条引导这条路径？",
                "如果背景换成一面平墙，人物与空间的关系会怎样改变？",
            ],
            "questions_en": [
                "Cover the eyes, then the mouth corner: how much of the expression's enigma remains?",
                "From face to hands to landscape, which lines guide your path?",
                "How would the relation between sitter and space change against a flat wall?",
            ],
            "vocab": [
                vocab("晕涂法", "Sfumato", "通过极细的明暗与色层过渡消除硬轮廓，让形体像在烟雾中显现。", "Eliminating hard contours through fine tonal glazes so forms emerge as if through smoke."),
                vocab("空气透视", "Aerial perspective", "用明度、冷暖与清晰度的变化表现物体远近。", "Using value, temperature and sharpness to convey distance."),
                vocab("明暗对照", "Chiaroscuro", "通过明暗的强烈或柔和对比塑造体积与光感。", "Modeling volume and light through contrast between light and dark."),
            ],
        },
    },
    {
        "id": "pissarro-garden", "artwork_id": "pissarro-garden",
        "title_zh": "蓬图瓦兹的花园", "title_en": "The Garden of the Mathurins, Pontoise",
        "artist_zh": "卡米耶·毕沙罗", "artist_en": "Camille Pissarro", "year": "1877",
        "collection": "印象派与日常风景",
        "image": "/artilus/paintings/pissarro-garden.jpg",
        "lesson_zh": "从前景的花园走向远处建筑，说一说光线如何穿过不同层次的空间。",
        "lesson_en": "Move from the garden toward the buildings and observe how light connects different planes of space.",
        "hotspots": [
            hotspot("foreground", [0.03, 0.47, 0.54, 0.50], "前景花园的碎笔触", "The foreground garden: broken strokes",
                    "放大的枝叶里能看到多少种绿色？笔触是连续的线，还是一小点一小点的色块？",
                    "How many greens appear in the foliage? Are strokes continuous lines or small dabs of colour?",
                    "印象派画家常用并置的短笔触记录光在植物表面的闪烁，观众的视觉会把相邻色点混合成整体印象。",
                    "Impressionist painters used juxtaposed short strokes to record flickering light; the viewer's eye blends neighbouring dabs into an overall impression."),
            hotspot("buildings", [0.42, 0.10, 0.44, 0.48], "中景的房屋与院落", "The middle-ground houses and walls",
                    "比较植物边缘和建筑边缘的清晰度：哪里更松、哪里更有结构？",
                    "Compare the edges of foliage with buildings: which is looser, which more structured?",
                    "建筑用较整的色块和水平、垂直线组织，但边缘仍保留笔触的松动感，没有变成僵硬的轮廓线。",
                    "Buildings are organized with broader colour blocks and horizontal or vertical accents, yet their edges retain loose brushwork rather than hard outlines."),
            hotspot("sky-light", [0.56, 0.01, 0.42, 0.28], "天空与光", "The sky and light",
                    "看天空与屋顶交界处的颜色：亮部和阴影是纯白或纯黑吗？",
                    "Look at the sky–roof boundary: are highlights pure white or shadows pure black?",
                    "亮部常混入暖黄或淡蓝，阴影保留冷暖倾向，使日常风景显得明亮而空气流动。",
                    "Highlights carry warm yellow or pale blue; shadows keep temperature shifts, giving the everyday scene airy brightness."),
        ],
        "education": {
            "overview_zh": "毕沙罗长期在蓬图瓦兹一带描绘乡村与花园生活。这幅画把住宅、花园和日常生活放在同一画面里，用碎笔触和明亮色彩表现光线的流动。",
            "overview_en": "Pissarro painted rural and garden life around Pontoise for many years. This work places houses, garden and everyday life in one view, using broken brushwork and bright colour to register moving light.",
            "points": [
                point("日常题材", "Everyday subject", "花园、院墙与民居不是宏大历史场景，却是印象派反复观察的光与生活现场。", "Gardens, walls and modest houses — not grand history — became Impressionism's field for observing light and life."),
                point("碎笔触与视觉混合", "Broken brushwork and optical mixture", "短笔触把不同颜色并置，靠近时是色点，退后时在眼中融合成光感。", "Short strokes place colours side by side: dabs up close, blended light at a distance."),
                point("前景到中景的层次", "Foreground to middle ground", "浓密的花园占据下方，房屋形成水平带，天空打开上方的呼吸空间。", "Dense garden anchors the lower half, houses form a horizontal band, and the sky opens breathing room above."),
            ],
            "questions_zh": [
                "退后两步再看前景：原本分离的色点有没有在视觉里混合？",
                "找出画面中最亮和最暗的地方，它们分别出现在植物还是建筑上？",
                "如果只用一个光滑的绿色色块替代花园区，画面的光线感会损失什么？",
            ],
            "questions_en": [
                "Step back from the foreground: do separate dabs blend optically?",
                "Find the brightest and darkest passages — are they on foliage or architecture?",
                "If the garden were one smooth green block, what sense of light would be lost?",
            ],
            "vocab": [
                vocab("碎笔触", "Broken brushwork", "用分散的短促笔触而非均匀涂抹来表现光色变化。", "Using separate short strokes instead of smooth blending to register light and colour."),
                vocab("视觉混合", "Optical mixture", "相邻色点在一定观看距离下由眼睛混合成新的色彩印象。", "Neighbouring dabs blend in the eye at a viewing distance into a new colour impression."),
                vocab("印象派", "Impressionism", "19 世纪后期强调户外光色与瞬间视觉印象的绘画潮流。", "A late-19th-century movement emphasising outdoor light and fleeting visual impressions."),
            ],
        },
    },
    {
        "id": "last-supper", "artwork_id": "last-supper",
        "title_zh": "最后的晚餐", "title_en": "The Last Supper",
        "artist_zh": "列奥纳多·达·芬奇", "artist_en": "Leonardo da Vinci", "year": "约 1495–1498",
        "collection": "米兰恩宠圣母教堂",
        "image": "/artilus/paintings/last-supper.jpg",
        "lesson_zh": "沿着透视消失线找到画面中心，再观察人物姿态如何形成一组组叙事节奏。",
        "lesson_en": "Follow the perspective lines to the central figure, then observe the rhythm of gestures among the groups.",
        "hotspots": [
            hotspot("center", [0.37, 0.12, 0.26, 0.58], "中心的基督", "Christ at the centre",
                    "看基督的头部与双手如何构成稳定的三角形，而周围人物却在剧烈反应。",
                    "See how Christ's head and hands form a stable triangle while the figures around him react sharply.",
                    "中心人物以安静的轮廓和较少的动态稳住画面，成为所有视线与情绪的交汇点。",
                    "The central figure anchors the scene with a quiet outline and minimal movement, becoming the meeting point of sight lines and emotion."),
            hotspot("right-group", [0.61, 0.15, 0.34, 0.56], "右侧门徒的群像", "The right-hand group",
                    "数一数人物被分成几人一组？他们的手势分别朝向谁？",
                    "Count how figures are grouped in threes. Toward whom do their gestures turn?",
                    "门徒被组织成三组三人，身体转向、手势和表情彼此拉扯，把一句宣告引发的惊讶凝固成节奏。",
                    "The disciples are arranged in groups of three; turning bodies, gestures and expressions freeze the shock of an announcement into rhythm."),
            hotspot("table", [0.10, 0.62, 0.64, 0.30], "桌面、餐具与透视", "The table, objects and perspective",
                    "沿着桌沿、天花板线条找一找它们汇聚到哪里。",
                    "Follow the table edge and ceiling lines: where do they converge?",
                    "一点透视的消失点落在基督头部附近，桌布、餐具与窗洞共同把空间推向画面中心。",
                    "The one-point perspective vanishing point sits near Christ's head; tablecloth, vessels and windows drive space toward the centre."),
        ],
        "education": {
            "overview_zh": "达·芬奇在米兰恩宠圣母教堂餐厅绘制了这幅大型壁画，表现耶稣宣布门徒中有人将背叛他之后的一瞬间。画面采用实验性干壁技法，材料与年代使其保存状况较为脆弱。",
            "overview_en": "Leonardo painted this large refectory wall for Santa Maria delle Grazie in Milan, showing the instant after Christ announces that one of his disciples will betray him. An experimental dry-wall technique has left it unusually fragile over time.",
            "points": [
                point("一点透视", "One-point perspective", "桌沿、天花板与墙面的线条共同指向画面中心，把观者视线锁定在基督头部附近。", "Table edges, ceiling and wall lines converge centrally, locking the viewer's gaze near Christ's head."),
                point("三组三人的节奏", "Rhythm of groups of three", "十二位门徒分成四组三人，每组手势与身体方向不同，形成波浪般的叙事节奏。", "Twelve disciples form groups of three with distinct gestures and bodily turns, creating a wave-like narrative rhythm."),
                point("瞬间的戏剧性", "Drama of a single instant", "画面不是平静的晚餐，而是话语落下后众人反应被凝固的瞬间；中心安静与四周骚动形成对照。", "The scene is not a calm supper but a frozen instant of reaction; central stillness contrasts with surrounding agitation."),
            ],
            "questions_zh": [
                "用尺子（或直线）连接桌沿与天花板，看看消失点落在画面哪里。",
                "任选一组门徒，描述他们的手势如何把注意力引向中心或彼此。",
                "比较中心人物的安静与外圈人物的动作，画面用什么方式制造张力？",
            ],
            "questions_en": [
                "Align a straight edge along the table and ceiling: where does the vanishing point fall?",
                "Pick one group of disciples: how do their gestures point toward the centre or each other?",
                "Compare the central stillness with outer movement — how is tension constructed?",
            ],
            "vocab": [
                vocab("一点透视", "One-point perspective", "平行线汇聚到单一消失点的线性透视方法。", "Linear perspective in which parallel lines converge on a single vanishing point."),
                vocab("消失点", "Vanishing point", "透视中平行线在远处汇聚的点。", "The point where parallel lines appear to meet in the distance."),
                vocab("叙事节奏", "Narrative rhythm", "通过人物分组、姿态重复与变化组织的视觉节奏。", "Visual rhythm built through grouping, repeated and varied gestures."),
            ],
        },
    },
    {
        "id": "annunciation", "artwork_id": "annunciation",
        "title_zh": "天使报喜", "title_en": "Annunciation",
        "artist_zh": "列奥纳多·达·芬奇", "artist_en": "Leonardo da Vinci", "year": "约 1472–1476",
        "collection": "佛罗伦萨乌菲兹美术馆",
        "image": "/artilus/paintings/annunciation.jpg",
        "lesson_zh": "比较人物、庭院与远山三个空间层次，找出用来建立深度的物体和视线。",
        "lesson_en": "Compare the figures, courtyard and distant mountains. Which objects and sight lines establish depth?",
        "hotspots": [
            hotspot("angel", [0.06, 0.14, 0.36, 0.66], "报喜天使的手势", "The angel's gesture",
                    "看天使的右臂、翅膀与手中的百合如何形成一条斜线，它指向谁？",
                    "Follow the angel's arm, wing and lily: what line do they form and toward whom does it point?",
                    "天使身体前倾、衣褶呈流动曲线，手臂与百合把动作和视线引向右侧的玛利亚。",
                    "The leaning body and flowing drapery form curves; arm and lily direct gesture and gaze toward Mary."),
            hotspot("mary", [0.50, 0.20, 0.32, 0.66], "玛利亚的回应", "Mary's response",
                    "观察玛利亚的手与书：她是继续阅读，还是身体转向了来访者？",
                    "Look at Mary's hand and book: does she keep reading or turn toward the visitor?",
                    "玛利亚一手轻抬、身体微微后转，姿态同时包含阅读的中断与安静的回应。",
                    "One hand lifts slightly as her body turns — the pose holds both an interrupted reading and a quiet response."),
            hotspot("landscape", [0.55, 0.04, 0.43, 0.34], "庭院与远山", "The walled garden and distant hills",
                    "从前景草坡到庭院墙再到远山，轮廓清晰度和颜色如何逐层变化？",
                    "From foreground slope to garden wall to far hills, how do sharpness and colour change layer by layer?",
                    "庭院墙建立中景边界，远山用偏蓝的淡色与柔和轮廓退向远处，形成空气透视。",
                    "The garden wall sets a middle-ground boundary; distant hills recede in pale blue and soft contours through aerial perspective."),
        ],
        "education": {
            "overview_zh": "这是达·芬奇早期在佛罗伦萨创作的大型宗教叙事画。画面把天使报喜的瞬间放在一座有围墙的花园前，人物手势、庭院和远山共同组织出叙事与空间。",
            "overview_en": "One of Leonardo's early large narrative panels from Florence. The Annunciation is set before a walled garden, with gestures, courtyard and distant hills jointly organizing story and space.",
            "points": [
                point("手势叙事", "Narrative gesture", "天使前倾与玛利亚微转的身体形成对话，即使没有文字，动作本身也在推进故事。", "The angel's lean and Mary's slight turn create a dialogue; gesture advances the story without words."),
                point("三层空间", "Three spatial layers", "前景草坡与人物、中景庭院墙、远景山丘依次后退，层次清楚。", "Foreground slope and figures, middle-ground garden wall, distant hills recede in clear succession."),
                point("线条与节奏", "Line and rhythm", "翅膀、衣褶和手臂的曲线与庭院墙的水平线、树木的垂直线相互平衡。", "Curves of wings, drapery and arms balance the horizontal wall and vertical trees."),
            ],
            "questions_zh": [
                "用视线跟随天使手臂—百合—玛利亚的方向，这条线如何组织左右两个人物？",
                "找出庭院墙的位置：它把画面分成了哪两个空间？",
                "比较近处草坡和远处山丘的颜色与边缘，哪个更清楚？为什么？",
            ],
            "questions_en": [
                "Follow the angel's arm–lily–Mary line: how does it organize the two figures?",
                "Locate the garden wall: which two spaces does it divide?",
                "Compare near slope and far hills in colour and edge: which is clearer, and why?",
            ],
            "vocab": [
                vocab("天使报喜", "Annunciation", "基督教艺术中天使向玛利亚告知受孕消息的题材。", "The Christian subject of the angel announcing to Mary."),
                vocab("姿态", "Gesture", "人物身体、手臂与头部朝向所传达的动作与情绪。", "Movement and feeling conveyed by body, arm and head orientation."),
                vocab("空间层次", "Spatial depth", "通过遮挡、大小、清晰度与色彩变化建立的近中远关系。", "Near, middle and far relations built through overlap, scale, sharpness and colour."),
            ],
        },
    },
    {
        "id": "lady-ermine", "artwork_id": "lady-ermine",
        "title_zh": "抱银鼠的女子", "title_en": "Lady with an Ermine",
        "artist_zh": "列奥纳多·达·芬奇", "artist_en": "Leonardo da Vinci", "year": "约 1489–1491",
        "collection": "克拉科夫恰尔托雷斯基博物馆",
        "image": "/artilus/paintings/lady-ermine.jpg",
        "lesson_zh": "观察人物的肩、头与银鼠分别朝向哪里。不同方向怎样让静态肖像充满动势？",
        "lesson_en": "Compare the directions of the sitter's shoulders, head and the ermine. How do they animate a still portrait?",
        "hotspots": [
            hotspot("face", [0.21, 0.05, 0.46, 0.33], "转头的瞬间", "The turned head",
                    "看人物的脸转向画面哪一侧，而身体又朝向哪里？",
                    "Which side does the face turn toward, and where does the body face?",
                    "头部转向与身体形成角度差，使肖像不是静止正面照，而像捕捉到一个刚发生的转头动作。",
                    "The head turns away from the body's axis, making the portrait feel like a captured turn rather than a static frontal pose."),
            hotspot("ermine", [0.17, 0.47, 0.48, 0.31], "怀中的银鼠", "The ermine",
                    "观察银鼠身体的曲线、耳朵和爪子，它和人物的手、衣袖如何接触？",
                    "Follow the ermine's curved body, ear and claws: how do they meet the hand and sleeve?",
                    "银鼠的暗色眼睛与亮色皮毛形成小而集中的对比，曲线身体把视线引向人物的手。",
                    "The ermine's dark eye and pale fur form a compact contrast; its curved body leads the eye toward the hand."),
            hotspot("hand", [0.47, 0.39, 0.40, 0.38], "托住银鼠的手", "The hand supporting the ermine",
                    "看手指的关节、明暗和长度，光从哪里落在手背上？",
                    "Observe knuckles, shadows and length: where does light strike the back of the hand?",
                    "手部用精确的解剖结构和柔和明暗塑造体积，与深色背景形成清晰轮廓。",
                    "Careful anatomy and soft modelling give the hand volume, with a clear silhouette against the dark background."),
        ],
        "education": {
            "overview_zh": "这幅肖像约创作于 1489–1491 年，画中女子怀抱一只白鼬（银鼠）。深色背景让人物、手与动物从环境中凸显，四分之三侧身和转头姿态带来微妙的动势。",
            "overview_en": "Painted c. 1489–1491, this portrait shows a woman holding an ermine. A dark background isolates sitter, hand and animal, while the three-quarter turn and turned head create subtle movement.",
            "points": [
                point("相反方向的呼应", "Counterpoint of directions", "身体、头部和银鼠朝向不同方向，视线在几个朝向之间往返，使静态肖像产生张力。", "Body, head and ermine face different ways; the eye moves among them, giving a still portrait tension."),
                point("明暗塑造体积", "Light and shadow model form", "面部与手部的柔和明暗过渡塑造圆润体积，而深背景加强了轮廓。", "Soft transitions on face and hand model volume while the dark ground strengthens contours."),
                point("动物作为视觉线索", "The animal as visual cue", "银鼠既是身份与象征的线索，也在构图上平衡人物与手的位置。", "The ermine works as an emblematic cue and balances the sitter and hand compositionally."),
            ],
            "questions_zh": [
                "分别指出人物的脸、肩膀和银鼠朝向，画一画它们形成的方向线。",
                "观察背景：如果换成明亮风景，人物轮廓会发生什么变化？",
                "找出画面最亮的小点与最暗的区域，它们如何引导视线？",
            ],
            "questions_en": [
                "Mark the directions of face, shoulders and ermine; trace the lines they form.",
                "What would change if the dark ground became a bright landscape?",
                "Find the brightest point and darkest zone: how do they steer your gaze?",
            ],
            "vocab": [
                vocab("四分之三侧面", "Three-quarter view", "人物身体或头部相对画面转过约四分之三的角度。", "A body or head turned about three-quarters away from frontal view."),
                vocab("对位呼应", "Counterpoint", "不同元素朝向、位置或节奏相互平衡与呼应。", "Elements balanced and answered through differing directions, positions or rhythms."),
                vocab("体积感", "Volume", "通过明暗与透视让平面形象显得有厚度和空间。", "Making a flat figure feel thick and spatial through light, shadow and perspective."),
            ],
        },
    },
    {
        "id": "portrait-musician", "artwork_id": "portrait-musician",
        "title_zh": "音乐家肖像", "title_en": "Portrait of a Musician",
        "artist_zh": "列奥纳多·达·芬奇", "artist_en": "Leonardo da Vinci", "year": "约 1483–1487",
        "collection": "米兰盎博罗削图书馆",
        "image": "/artilus/paintings/portrait-musician.jpg",
        "lesson_zh": "留意乐谱、目光与明暗交界。画家如何用一个动作提示人物的身份？",
        "lesson_en": "Notice the score, gaze and changing light. How does one gesture reveal something about this person?",
        "hotspots": [
            hotspot("face", [0.23, 0.03, 0.46, 0.33], "尚未完成的脸", "The more finished face",
                    "比较脸部与衣服的完成度：哪里的边缘更清楚、塑造更充分？",
                    "Compare face and clothing: where are edges clearer and modelling fuller?",
                    "面部经过较充分的明暗塑造，而身体和纸卷保留较松的笔触，呈现出未完成作品特有的过渡。",
                    "The face is more fully modelled while body and paper retain looser strokes, showing the transition of an unfinished work."),
            hotspot("score", [0.05, 0.38, 0.36, 0.32], "手中的乐谱", "The sheet of music",
                    "看乐谱上的线条与人物手势：这个物件为什么能提示他的身份？",
                    "Look at the notation lines and the gesture: how does this object signal identity?",
                    "乐谱作为图像线索（attribute）把人物放进音乐语境；在肖像学中，物件常代替文字说明身份。",
                    "The score acts as an attribute placing the sitter in a musical context; in portraiture objects often identify sitters without text."),
            hotspot("hand", [0.49, 0.66, 0.44, 0.30], "握持纸卷的手", "The hand holding the paper",
                    "观察手指与纸卷的关系：手是在展示、递出，还是刚被打断？",
                    "How does the hand meet the paper: presenting, offering or interrupted?",
                    "手部与纸卷构成斜向线条，把左侧的乐谱和人物面部连接起来，也让动作显得像瞬间停顿。",
                    "Hand and paper form a diagonal linking the score to the face, making the gesture feel momentarily paused."),
        ],
        "education": {
            "overview_zh": "这幅半身肖像约作于 1483–1487 年，画中年轻男子手持乐谱。画作似乎尚未完全完成，面部塑造比衣袍更充分；人物具体身份在研究中仍有讨论。",
            "overview_en": "This half-length portrait, c. 1483–1487, shows a young man holding a sheet of music. The work appears unfinished, with the face more developed than the drapery; the sitter's identity remains debated.",
            "points": [
                point("完成度的差异", "Degrees of finish", "脸部的明暗与结构更充分，衣服、头发与纸卷相对概括，形成可见的创作过程。", "The face is more fully modelled than clothing, hair and paper, leaving the working process visible."),
                point("物件作为线索", "Objects as clues", "乐谱不是装饰，而是提示人物职业与身份的视觉线索；肖像不靠文字也能讲述身份。", "The score is not decoration but a visual clue to profession and identity, telling without text."),
                point("明暗与视线", "Light and gaze", "面部高光与颈部暗部建立体积，人物目光偏离观者，让肖像带有思考或停顿的感觉。", "Highlights on the face and shadow at the neck build volume; an averted gaze lends thoughtfulness or pause."),
            ],
            "questions_zh": [
                "把脸和衣服分开看：哪部分更像已经完成，哪部分还保留草图感？",
                "乐谱和手势让你对人物身份产生了什么猜测？依据是什么？",
                "观察人物目光的方向：他是在看我们，还是看向画外某处？",
            ],
            "questions_en": [
                "Look at face and clothing separately: which seems finished, which still sketch-like?",
                "What does the score and gesture suggest about identity, and from what evidence?",
                "Follow the gaze: does the sitter look at us or beyond the frame?",
            ],
            "vocab": [
                vocab("未完成作品", "Unfinished work", "保留部分草稿或概括处理、未达到最终完成度的作品。", "A work retaining sketch-level or abbreviated passages without reaching final finish."),
                vocab("图像线索", "Attribute", "用来标识人物身份、职业或象征意义的物件。", "An object identifying a figure's identity, profession or symbolic meaning."),
                vocab("半身肖像", "Half-length portrait", "表现人物头部至腰部或胸部范围的肖像形式。", "A portrait showing the sitter from head to waist or chest."),
            ],
        },
    },
]

manifest = {
    "title_zh": "在细节中读画：高清扫描观察展",
    "title_en": "Reading Paintings in Detail: A Close-Looking Exhibition",
    "source_note_zh": "本展使用仓库内现有的开放数字图像，并基于原始像素生成 3× Lanczos 细节增强裁切与轻度锐化。它用于观察与教学，不代表馆藏原始显微扫描分辨率或色彩管理结果。",
    "source_note_en": "This exhibition uses local open digital reproductions and generates 3x Lanczos detail crops with light unsharp masking. It supports observation and teaching; it is not a museum-grade raw scan or a colour-managed capture.",
    "enhancement": "3x Lanczos + light unsharp mask",
    "guide": GUIDE,
    "exhibits": [],
}

for exhibit in EXHIBITS:
    source = paintings / Path(exhibit["image"]).name
    if not source.is_file():
        raise SystemExit(f"missing painting image: {source}")
    image = Image.open(source).convert("RGB")
    width, height = image.size
    exhibit["source_width"] = width
    exhibit["source_height"] = height
    exhibit["rights_zh"] = RIGHTS_ZH
    exhibit["rights_en"] = RIGHTS_EN
    for spot in exhibit["hotspots"]:
        rx, ry, rw, rh = spot["rect"]
        x0 = max(0, min(width - 1, round(rx * width)))
        y0 = max(0, min(height - 1, round(ry * height)))
        x1 = max(x0 + 16, min(width, round((rx + rw) * width)))
        y1 = max(y0 + 16, min(height, round((ry + rh) * height)))
        crop = image.crop((x0, y0, x1, y1))
        scale = 3
        target_size = (crop.width * scale, crop.height * scale)
        max_edge = max(target_size)
        if max_edge > 1280:
            factor = 1280 / max_edge
            target_size = (max(1, round(target_size[0] * factor)), max(1, round(target_size[1] * factor)))
        enlarged = crop.resize(target_size, Image.Resampling.LANCZOS)
        enlarged = enlarged.filter(ImageFilter.UnsharpMask(radius=1.4, percent=95, threshold=3))
        filename = f"{exhibit['id']}-{spot['id']}.jpg"
        enlarged.save(scans / filename, "JPEG", quality=88, optimize=True)
        spot["detail_image"] = f"/artilus/scans/{filename}"
        spot["detail_width"], spot["detail_height"] = enlarged.size
        spot["crop_pixels"] = [x0, y0, x1, y1]
        spot["scale"] = round(target_size[0] / crop.width, 2)
    manifest["exhibits"].append(exhibit)

target = backend_data / "scan.json"
target.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
print(f"Generated {len(manifest['exhibits'])} scan exhibits with {sum(len(e['hotspots']) for e in manifest['exhibits'])} detail crops -> {target}")
