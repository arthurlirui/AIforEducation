"""Export curated Artilus content and locally available artwork images.

No network access. The artwork metadata intentionally distinguishes the
public-domain original from the unverified provenance of local digital files.
"""
from __future__ import annotations

import argparse
import copy
import importlib.util
import json
import shutil
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--repo", type=Path, required=True)
args = p.parse_args()
repo: Path = args.repo.resolve()
portal = repo / "Portal"
source = portal / "frontend" / "public" / "artilus"
(source / "paintings").mkdir(parents=True, exist_ok=True)
(portal / "backend" / "app" / "data").mkdir(parents=True, exist_ok=True)

spec = importlib.util.spec_from_file_location(
    "artrealm_masterpieces",
    repo / "ArtRealm3D" / "backend" / "app" / "data" / "masterpieces.py",
)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
starry = copy.deepcopy(next(x for x in module.MASTERPIECES if x["id"] == "starry-night"))
chapters = [{
    "id": chapter["id"],
    "title": chapter["title"],
    "subtitle": chapter["subtitle"],
    "text": chapter["text"],
    "duration": chapter["duration"],
    "artwork": "starry-night",
} for chapter in starry["chapters"]]

# Curated bilingual transformations of the six Starry Night chapters. The
# original chapter tour remains untouched below; chapter_ids preserve its link
# to the appreciation while avoiding the source's unsupported quotations and
# overly certain claims.
starry_appreciation_chapters = {
    "intro": (
        "1889年6月，梵高在法国南部圣雷米的圣保罗疗养院创作《星月夜》。画面并非对一次夜空的定点写生，而是把疗养院一带的景致、记忆与想象组织成新的夜景。先从整体观看：大地的暗色托住流动的天空，画面由此在现实观察与个人感受之间展开。",
        "Van Gogh painted The Starry Night in June 1889, while staying at the asylum of Saint-Paul in Saint-Rémy in the south of France. Rather than a literal record of one night's sky, the picture brings together the landscape around the asylum, memory and imagination. Begin with the whole composition: the dark earth supports a mobile sky, while observed surroundings and personal feeling meet in a single nocturne.",
    ),
    "sky": (
        "视线随后被天空中十一颗星辰及其明亮光晕牵引。长短不一、方向不断转换的笔触构成巨大旋涡与横向云带；深蓝的底色、较浅的蓝色曲线和黄白亮点让天空同时拥有深度和表面节奏。与其把旋涡等同于某种科学模型，不如观察这些可见笔触如何让静态画面产生持续运动的错觉。",
        "Eleven stars and their bright halos then draw the eye into the sky. Strokes of different lengths and changing directions form a large spiral and broad horizontal currents. Deep blue ground colours, lighter blue curves and yellow-white accents give the sky both depth and a rhythmic painted surface. Rather than treating the spiral as an illustration of a scientific model, look at how these visible strokes make a still image seem to keep moving.",
    ),
    "cypress": (
        "前景左侧的丝柏以近乎黑色的绿向上翻腾，树冠接触天空，把地面与夜空连成一体。丝柏在地中海墓地传统中常带哀悼联想，但画面中的树木首先是强劲的纵向形体：暗色、尖顶和弯曲枝叶与天空的旋流相互呼应。",
        "At the left edge of the foreground, a cypress rises in green so dark that it approaches black. Its upper branches reach into the sky and connect earth with heaven in purely spatial terms. Cypresses can carry funerary associations in Mediterranean culture, but here the tree is first a forceful vertical form: its dark mass, pointed silhouette and twisting branches answer the currents above.",
    ),
    "village": (
        "丝柏之后，低矮屋顶、窗口与教堂尖顶组成几何秩序较强的小镇。较稳定的横竖线与天空的曲线形成节奏对照；教堂尖顶又在丝柏之外提供了第二个向上的视觉支点。这个村庄不是圣雷米街景的逐一测绘，而应理解为夜景构想的一部分。",
        "Beyond the cypress, low roofs, windows and a church spire establish a more geometric village. Its comparatively stable horizontal and vertical accents counter the curves of the sky, while the spire offers a second upward thrust besides the cypress. This is not a building-by-building survey of Saint-Rémy; the village belongs to the painting's constructed vision of night.",
    ),
    "spirit": (
        "作品的张力不等于‘天空危险、村庄安全’：旋涡、星光、丝柏与教堂共同参与同一套明暗和方向组织。运动与安定、浓重蓝黑与黄白光晕同时存在，因此观者可以在动荡的形式中读到对秩序和安宁的追求，而不必把某种心理判断当作已经证实的画家意图。",
        "The painting's tension is not a simple opposition between a dangerous sky and a safe village. Spirals, starlight, cypress and church all take part in the same organisation of tonal values and directions. Movement coexists with stillness, and deep blue-black with yellow-white halos. Viewers can therefore read a search for order and repose within restless form without presenting a psychological interpretation as the artist's proven intention.",
    ),
    "epilogue": (
        "梵高在1890年7月去世；这幅画后来的公众声誉属于其后的收藏、展览与研究历史，不能简单说成他生前已经获得同样的名声。今天作品藏于纽约现代艺术博物馆。回望六章，可从窗外景致出发，依次辨认天空、丝柏与村庄，再回到整幅画如何让不安和宁静并存。",
        "Van Gogh died in July 1890. The painting's later public fame belongs to the subsequent history of collecting, exhibition and scholarship; it should not simply be projected back onto his lifetime. The work is now in The Museum of Modern Art, New York. Retrace the six chapters from the landscape around the asylum through sky, cypress and village, then return to the way the whole picture holds unease and quiet together.",
    ),
}
starry_appreciation_plan = [
    ("overview", "进入圣雷米的夜", "Entering the Night at Saint-Rémy", ["intro", "sky"]),
    ("visual", "丝柏、村庄与形式张力", "Cypress, Village and Visual Tension", ["cypress", "village"]),
    ("context", "从心理风景到后世观看", "From Inner Landscape to Later Viewing", ["spirit", "epilogue"]),
]
appreciations = {
    "starry-night": [
        dict(
            id=section_id,
            title_zh=title_zh,
            title_en=title_en,
            chapter_ids=chapter_ids,
            text_zh="\n\n".join(starry_appreciation_chapters[chapter][0] for chapter in chapter_ids),
            text_en="\n\n".join(starry_appreciation_chapters[chapter][1] for chapter in chapter_ids),
        )
        for section_id, title_zh, title_en, chapter_ids in starry_appreciation_plan
    ],
}
appreciations.update({
    "mona-lisa": [
        dict(
            id="overview", title_zh="人物与远方同在", title_en="A Figure within a Vast Landscape",
            text_zh="这幅半身肖像没有把人放进封闭的室内背景：画中人面向观者，双手交叠，远处山水向她身后延展。近距离的人物存在感与辽阔的自然空间因此成为同一件事的两面。观看时，可以先从稳定的手势回到目光，再沿人物轮廓寻找她与环境之间的联系。",
            text_en="This half-length portrait does not isolate its sitter within a closed interior. She faces us with folded hands while an expansive landscape recedes behind her. Immediate human presence and distant natural space are thus two parts of the same construction. Move from the anchored hands back to her gaze, then follow her silhouette to see how figure and setting are joined.",
        ),
        dict(
            id="visual", title_zh="渐隐轮廓与空气透视", title_en="Soft Transitions and Aerial Perspective",
            text_zh="头部、胸部与手臂构成稳定的金字塔式结构，交叠的双手在下方收束，侧转的身体又让姿态免于僵硬。列奥纳多以晕涂法压低眼眶、嘴角等处的生硬边界，使表情似乎随观看角度变化。人物前方的暖褐与远处偏蓝灰的山水形成色温层次；岩石、道路与水面逐渐降低反差，拉开空气透视的深度。",
            text_en="Head, torso and arms establish a stable pyramidal design, closed at the bottom by the folded hands, while the turned body prevents the pose from becoming rigid. Leonardo's sfumato suppresses hard contours around areas such as the eyes and mouth, making expression appear to shift with close looking. Warm browns near the figure give way to cooler blue-grey rocks, paths and water. Their diminishing contrast builds depth through aerial perspective.",
        ),
        dict(
            id="context", title_zh="从佛罗伦萨到卢浮宫", title_en="From Florence to the Louvre",
            text_zh="作品通常被认为描绘佛罗伦萨女子丽莎·盖拉尔迪尼，创作始于16世纪初，并在列奥纳多手中延续了多年。画家晚年前往法国，作品随后进入法国王室收藏，今天陈列于卢浮宫。人物身份与创作过程长期受到研究；欣赏时可以把这些通行事实与层出不穷的身份猜想区分开，先让可见的姿态和风景说话。",
            text_en="The sitter is generally identified as Lisa Gherardini of Florence. Work began in the early sixteenth century and occupied Leonardo over an extended period. He spent his final years in France, and the painting subsequently entered the French royal collection; it is now in the Louvre. Its identity and making have long been studied, so established history should be distinguished from newer identification theories while pose and landscape remain open to direct inspection.",
        ),
    ],
    "pissarro-garden": [
        dict(
            id="overview", title_zh="日常花园也是风景", title_en="The Everyday Garden as Landscape",
            text_zh="画面描绘的不是荒野名胜，而是一处有人居住、照料的花园。宽大的住宅占据右侧，小径、花床与高大树木在中央和左侧展开，小人物提供了日常的尺度。观者仿佛站在园径入口：既可以沿小路进入，也可以停驻观察树荫、建筑与天空怎样共同构成一个可居的空间。",
            text_en="Rather than a celebrated wilderness, the painting presents an inhabited and tended garden. A broad house occupies the right; paths, flower beds and tall trees unfold across the centre and left, while small figures establish an everyday scale. We seem to stand at the entrance to a garden path, invited either to move inward or to pause over the way foliage, architecture and sky make a lived-in space.",
        ),
        dict(
            id="visual", title_zh="小径引导与碎笔色彩", title_en="Paths, Broken Touches and Colour",
            text_zh="前景小径由左下向园内弯入，花床的斜线与中央大树共同把视线送向中景；右侧白色墙面则提供明亮、稳定的边界。毕沙罗用并置的短笔触区分草地、叶丛和花叶受光面，绿色中夹着蓝灰与紫色阴影，少量红花和屋顶暖色成为节拍。天空的云笔与地面的碎笔彼此呼应，让不同区域保持同一种观察密度。",
            text_en="A path curves from the lower left into the garden. Diagonal beds and the central tree lead towards the middle distance, while the pale house wall at right supplies a bright, stable boundary. Pissarro separates grass, foliage and flowers with adjacent short touches, threading greens with blue-grey and violet shadows. Sparse reds and warm roof tones act as accents. Related broken marks in sky and ground give different zones a shared density of observation.",
        ),
        dict(
            id="context", title_zh="蓬图瓦兹与现代生活风景", title_en="Pontoise and a Landscape of Modern Life",
            text_zh="1877年，毕沙罗已在蓬图瓦兹一带多次工作和生活；这里的园地、坡地与城镇边缘是他反复研究的题材，而1870年代也是他印象派语言日趋成熟的时期。把花园与住宅同时收入画面，意味着风景不必排除人居秩序。画中的人物身份不必被猜成具体故事，光线、劳动痕迹与空间关系才是作品直接提供的线索。",
            text_en="By 1877 Pissarro had repeatedly lived and worked around Pontoise, whose gardens, slopes and town edges became recurring subjects during the maturing of his Impressionist practice. Including both garden and house rejects the idea that landscape must exclude human habitation. There is no need to invent biographies for the small figures: daylight, traces of cultivation and the organisation of space are the evidence the picture actually offers.",
        ),
    ],
    "last-supper": [
        dict(
            id="overview", title_zh="一句话引发的十二个反应", title_en="Twelve Responses to One Announcement",
            text_zh="作品把叙事停在基督宣告门徒中有人将背叛他的时刻。长桌横在画面前方，基督位于中央，十二使徒分为四组，每组三人；惊讶、询问和转首形成不同反应。中央的基督以低垂双手和展开轮廓保持相对安静，周围的动势因此更清楚，观者也得以在群像骚动与中心稳定之间来回阅读。",
            text_en="The narrative stops at Christ's announcement that one of the disciples will betray him. A long table spans the foreground, Christ occupies the centre, and the twelve apostles form four groups of three. Surprise, questioning and turning heads generate distinct responses. Christ's lowered hands and open, comparatively still silhouette anchor the centre, making the surrounding agitation legible and drawing the eye between collective disturbance and central composure.",
        ),
        dict(
            id="visual", title_zh="消失点、三人组与长桌", title_en="Vanishing Point, Triads and the Long Table",
            text_zh="天花板方格与两侧挂饰的透视线汇向基督头部附近，背后的窗景又为中心提供明亮出口。长桌和白桌布建立近乎水平的舞台，使身体前倾、抬手与侧转成为可比较的谱线。每组人物内部动作紧密，组与组之间则以手势和目光衔接；基督红蓝两色的衣着也在其他人物身上得到不同轻重的回响。",
            text_en="Perspective lines in the coffered ceiling and the side hangings converge near Christ's head, while the windows behind him open a luminous central distance. The long table and white cloth create an almost horizontal stage on which leaning bodies, raised hands and turning heads read like a measured sequence. Gestures and glances connect the three-person groups, and Christ's red and blue receive varied echoes across the other figures.",
        ),
        dict(
            id="context", title_zh="餐厅墙画与脆弱表面", title_en="A Refectory Mural and a Fragile Surface",
            text_zh="这幅作品约在1495至1498年间绘于米兰恩宠圣母修道院的餐厅，原本就与修士共同用餐的建筑空间发生关系。列奥纳多采用的是干墙面上的实验性绘制方法，并非典型的湿壁画工艺，颜料层很早便出现损伤，此后经历多次修复。今天分析构图时，应记得所见表面包含缺损与修复历史，而不能把每处颜色都当作完好初始状态。",
            text_en="Made around 1495–1498 for the refectory of Santa Maria delle Grazie in Milan, the work was conceived in relation to the room where friars shared meals. Leonardo used an experimental technique on a dry wall rather than conventional buon fresco. The paint surface suffered early deterioration and has undergone repeated restoration. Its composition remains highly legible, but not every passage of colour can be treated as an untouched original surface.",
        ),
    ],
    "annunciation": [
        dict(
            id="overview", title_zh="一次被山水放大的相遇", title_en="An Encounter Extended into Landscape",
            text_zh="天使加百列在左侧跪姿传报，玛利亚在右侧的书桌旁抬手回应，两人之间隔着一片开满野花的草地。近处的手势与远处的水岸、山峦形成尺度反差，宗教相遇因而不只发生在两个人物之间，也延伸到广阔世界。可从天使指向玛利亚的手势出发，再回到中央偏右的书桌和人物目光。",
            text_en="Gabriel kneels at the left to deliver his message, while Mary responds with a raised hand beside a reading desk at the right. A flowered meadow stretches between them. The near gestures contrast in scale with the distant shore and mountains, so the sacred encounter extends beyond the two figures into a wider world. Follow Gabriel's gesture towards Mary, then return to the desk and the exchange of looks.",
        ),
        dict(
            id="visual", title_zh="红衣对位与三重深度", title_en="Red Counterpoints and Three Zones of Depth",
            text_zh="天使与玛利亚的红色衣着在画面下缘形成左右对位，玛利亚深蓝披风的褶皱又把视线压回座位区域。雕花石桌以坚实的垂直形体介入两者之间，并与右侧建筑的明暗切面呼应。前景花草较清晰，围墙之后的水面与远山转为偏冷的灰蓝，于是人物花园、中间屏障和远景山水构成连续的三重深度。",
            text_en="The red garments of Gabriel and Mary form left-right counterpoints along the lower part of the picture, while the angular folds of Mary's dark blue mantle draw attention back to her seated figure. A carved stone lectern supplies a solid vertical between them and answers the sunlit edges of the architecture. Crisp foreground flowers give way beyond the wall to cooler blue-grey water and mountains, creating three successive zones of depth.",
        ),
        dict(
            id="context", title_zh="传统母题中的早期观察", title_en="Close Observation in an Early Religious Work",
            text_zh="《天使报喜》是列奥纳多早期作品，约作于1472至1476年，通常置于他与韦罗基奥作坊相关的训练背景中讨论，今藏乌菲兹美术馆。天使、经书、围墙花园等属于这一宗教母题的可识别元素；与此同时，远景的空气感与对动植物的细致处理显示出直接观察的兴趣。无需为每朵花都指定象征，形式本身已连接了叙事与观看经验。",
            text_en="The Annunciation is an early Leonardo, dated roughly 1472–1476 and generally discussed in relation to his training in Verrocchio's workshop; it is now in the Uffizi. Gabriel, the book and the enclosed garden belong to the subject's recognisable visual language. At the same time, the atmospheric distance and careful treatment of plants and living forms reveal close observation. Not every flower needs a fixed allegory for narrative and visual experience to reinforce one another.",
        ),
    ],
    "lady-ermine": [
        dict(
            id="overview", title_zh="三个方向构成的转身", title_en="A Turn Built from Three Directions",
            text_zh="这幅胸像没有采用完全正面的静止姿态：女子的肩部、头部与怀中动物各有方向，人物和动物的视线又在画面右侧汇合。纯黑背景删去室内陈设，让脸、手与浅色动物成为三个相互牵引的观看中心。她的克制表情与动物轻微的扭转形成对照，静穆中保留了刚要转身的动势。",
            text_en="This bust-length portrait avoids a completely frontal, motionless pose. The sitter's shoulders, head and the animal in her arms each point in a different direction, while the gazes of woman and animal converge towards the right. An almost black background removes the furnishings of a room, concentrating attention on face, hand and pale animal. Her controlled expression answers the creature's slight turn, preserving a sense of movement within restraint.",
        ),
        dict(
            id="visual", title_zh="明暗、怀抱与红蓝关系", title_en="Light, Embrace and Red-Blue Accents",
            text_zh="光线从左侧照亮面颊、胸前与手指，暗背景中的形体因而显得接近雕塑。手指顺着动物腹部弯曲，既表现环抱的力度，也把手与动物连接成一个整体。红色衣袖、蓝色披风和黑色珠链形成克制而清晰的色彩关系；细发带、项链与动物轮廓线则在较大明暗块面之间增加精细尺度。",
            text_en="Light from the left models the cheek, chest and fingers, making the forms appear almost sculptural against the dark ground. The fingers curve around the animal's body, conveying the pressure of an embrace and joining hand and creature into one shape. Red sleeves, a blue mantle and the black bead necklace establish a restrained colour scheme. Fine headband, jewellery and animal contours introduce a smaller scale within the broader passages of light and shade.",
        ),
        dict(
            id="context", title_zh="米兰宫廷中的肖像实验", title_en="Portraiture at the Milanese Court",
            text_zh="画中女子通常被认定为塞西莉亚·加莱拉尼，与米兰统治者卢多维科·斯福尔扎的宫廷有关；列奥纳多在1480至1490年代为该宫廷工作。题目中的银鼠和人物身份都引导过多种象征解释，但不应把某一种含义当成唯一定论。更稳妥的入口是观察转身姿态、共同视线和动物触感如何扩展当时宫廷肖像的表现方式。",
            text_en="The sitter is generally identified as Cecilia Gallerani, who was associated with the Milanese court of Ludovico Sforza, for whom Leonardo worked in the 1480s and 1490s. Both the ermine named in the traditional title and the sitter's identity have invited symbolic readings, but no single interpretation should be treated as exhaustive. A firmer starting point is the turned pose, shared direction of gaze and tactile presence of the animal within court portraiture of the period.",
        ),
    ],
    "portrait-musician": [
        dict(
            id="overview", title_zh="一张纸页提示的身份", title_en="Identity Suggested by a Sheet of Music",
            text_zh="深色背景前，一位戴红帽的年轻人手持展开的纸页，目光投向画面右侧。与许多只以面容和服饰表明身份的肖像相比，手中的乐谱让人物与音乐实践发生直接联系。人物并未正对观者，纸张也不只是附件：目光、手和纸页共同构成一个暂时停顿的动作。",
            text_en="Against a dark ground, a young man in a red cap holds an open sheet and looks towards the right. Unlike portraits that rely on face and dress alone, the sheet of music connects the sitter directly with musical practice. He does not squarely face us, and the paper is more than an accessory: gaze, hand and page together describe a momentary pause in action.",
        ),
        dict(
            id="visual", title_zh="精绘面部与宽阔衣块", title_en="A Modelled Face above Broad Garment Planes",
            text_zh="侧光逐层塑造鼻梁、眼眶和卷曲头发，红帽则以较平整的色块压住画面上缘。面部刻画细致，赭黄色衣袍的肩袖却保留宽阔、相对概括的块面，这种完成度的差异值得比较。下方发亮的纸页与红帽上下呼应，黑色衣身把两者连接，并让持纸的手成为视觉落点。",
            text_en="Side light models the bridge of the nose, eye sockets and curling hair, while the red cap closes the upper edge with a comparatively flat patch of colour. The face is finely described, but the ochre garment retains broad, summary planes across shoulders and sleeves; this difference in finish rewards comparison. The pale page answers the cap from below, while the dark torso links the two and lets the holding hand become a visual destination.",
        ),
        dict(
            id="context", title_zh="归属、身份与未完成之处", title_en="Attribution, Identity and Degrees of Finish",
            text_zh="作品通常归于列奥纳多，约作于1483至1487年的米兰时期，今藏盎博罗削图书馆。人物曾被比定为音乐家弗兰基诺·加富里奥等候选人，但身份没有获得毫无疑义的确证，纸页上的音乐信息也难以作为姓名证据。赏析应把馆藏归属、年代与可见乐谱，同后人提出的身份假说分开；衣袍的概括处理还可引导对作品完成状态的讨论。",
            text_en="Generally attributed to Leonardo and dated to about 1483–1487 during his Milanese period, the painting is now in the Veneranda Biblioteca Ambrosiana. The sitter has been identified with candidates including the musician Franchino Gaffurio, but no identification is beyond question, and the music on the page does not securely supply a name. Collection, date and the visible sheet should therefore be separated from later hypotheses; the summary garment also invites discussion of the painting's state of finish.",
        ),
    ],
    "ginevra-de-benci": [
        dict(
            id="overview", title_zh="半身像与半幅风景", title_en="A Bust Set against a Landscape",
            text_zh="年轻女子以略微侧转的姿态坐在画面前方，面容平静，目光避开观者，浅色皮肤与深色衣襟形成清晰对比。人物没有出现双手，构图集中在头、颈与肩部，却被身后的杜松丛和右侧远处的河岸、塔楼拉进一片开阔空间中。",
            text_en="A young woman sits slightly turned, her expression composed and her gaze avoiding the viewer. Pale skin contrasts with the dark garment at her neck. Her hands are absent from this composition, which concentrates on head, neck and shoulders while a juniper thicket behind her and a distant riverbank with towers at the right draw the sitter into an open landscape.",
        ),
        dict(
            id="visual", title_zh="杜松、卷发与柔和轮廓", title_en="Juniper, Curls and Soft Contours",
            text_zh="深色的杜松叶在人物头后围成一圈近乎光环的轮廓，细密的针叶与额前卷发彼此呼应；杜松的意大利语名称 ginepro 又与女子名字 Ginevra 构成双关。面部边界被极细腻的明暗过渡压低，没有生硬的勾线；城市研究者在画面表层发现指纹痕迹，提示画家可能曾用手指轻抹未干的颜料。",
            text_en="Dark juniper foliage gathers behind the sitter's head almost like a halo; fine needles answer the curls along her forehead. The Italian word for juniper, ginepro, also puns on the sitter's name, Ginevra. Contours of the face are softened by extremely subtle transitions of light and shade rather than hard outlines. Researchers have found fingerprints in the paint surface, suggesting the artist may have smoothed wet paint with his fingers.",
        ),
        dict(
            id="context", title_zh="华盛顿馆藏与裁切的画面", title_en="The Washington Panel and Its Cropped Edge",
            text_zh="作品通常归于列奥纳多早期创作，约作于1474至1478年，今藏华盛顿国家美术馆，也是美洲唯一公开展出的列奥纳多绘画。画板下缘可能经过裁切，原作或许原本包含手部；背面还绘有月桂与棕榈环绕杜松的图案与拉丁格言。观看时可以同时留意正面肖像与这件作品特殊的历史痕迹。",
            text_en="Usually dated to about 1474–1478 and now at the National Gallery of Art in Washington, the painting is generally accepted as an early Leonardo and is the only Leonardo painting on public view in the Americas. The lower edge of the panel appears to have been cropped, and the original may once have included the sitter's hands; the reverse carries a wreath of laurel and palm around juniper with a Latin motto. Keep both the portrait and this unusual material history in view.",
        ),
    ],
    "madonna-carnation": [
        dict(
            id="overview", title_zh="一朵花连接母子", title_en="A Single Flower Links Mother and Child",
            text_zh="玛利亚坐在室内窗边，膝上的圣婴转身伸手去够她指间的一朵康乃馨。母子之间没有夸张的动作，视线、手指与花朵构成一个紧凑的联系点；人物被置于拱形窗与暗色壁龛之间，安静而亲近。",
            text_en="Mary sits beside an indoor window while the Christ Child turns on her lap and reaches for the carnation she holds between her fingers. Nothing is exaggerated; gaze, fingers and flower form a compact point of connection. Between arched windows and a dark interior, the figures feel quiet and intimate.",
        ),
        dict(
            id="visual", title_zh="窗前山景、蓝衣与手势", title_en="Mountain Views, Blue Drapery and Gesture",
            text_zh="敞开的拱窗露出蓝绿色的山峦与天空，较冷的远景与室内的暖色人物形成层次。玛利亚的蓝色披风在膝前堆叠出厚重褶皱，袖口红色与右侧桌案上的花草细节增加暖色。圣婴圆润的肢体与玛利亚低垂的目光都指向中央那朵粉红花朵，使很小的动作成为画面重心。",
            text_en="Open arched windows reveal blue-green mountains and sky, their cooler distance setting off the warm figures inside. Mary's blue mantle gathers in heavy folds across her lap, with red at the sleeve and flowers beside the window adding warm accents. The Child's rounded limbs and Mary's lowered gaze direct attention to the pink carnation at the centre, making a very small action carry the composition.",
        ),
        dict(
            id="context", title_zh="早期宗教画与慕尼黑收藏", title_en="An Early Religious Panel in Munich",
            text_zh="这幅圣母与圣婴通常被视为列奥纳多早期作品，约作于1478至1480年，今藏慕尼黑老绘画陈列馆。康乃馨在当时的宗教图像中常与受难或母子之爱相联系，但具体含义不宜作单一断言。画面中熟练的晕涂与略显概括的局部，也常被用来讨论年轻画家的成长以及作坊协作的可能。",
            text_en="Usually treated as an early Leonardo and dated to about 1478–1480, the panel is now in the Alte Pinakothek in Munich. Carnations were often associated in religious imagery with the Passion or maternal love, though no single meaning should be treated as fixed. Its skilled soft modelling alongside slightly summary passages is often used to discuss the young artist's development and possible workshop collaboration.",
        ),
    ],
    "titian-portrait": [
        dict(
            id="overview", title_zh="黑色双排扣上的半身转身", title_en="A Half-Length Turn above Black Cloth",
            text_zh="画中是一位年轻男子：红褐色长发披到肩头，留着同色胡须，身穿黑色上衣，白色衬衣只在领口露出一线。身体略向画面右侧转动，头部转向观者附近，目光若有所思；右手在画面右下角轻握一片浅色布料，姿态平静而保持距离。",
            text_en="A young man with reddish-brown hair reaching his shoulders and a matching beard wears a black doublet, with a sliver of white shirt at the collar. His body turns slightly to the right while his head faces nearer the viewer, his gaze thoughtful. At lower right his right hand lightly holds a pale cloth, a calm pose that keeps its distance.",
        ),
        dict(
            id="visual", title_zh="暗背景中的侧光", title_en="Side Light against a Dark Ground",
            text_zh="光线从画面左侧照亮额头、鼻梁和脸颊，另一侧沉入暗部，面部的立体感因此格外清楚。背景与黑色上衣几乎融成一片，仅靠领口的白色和发色的暖红把人物从暗处托出。右下角手与布料的笔触较放松，与面部较细的塑造形成节奏差。",
            text_en="Light from the left illuminates forehead, nose and cheek while the far side recedes into shadow, making the modelling of the face especially legible. Background and black doublet nearly merge, with the white collar and warm red hair lifting the sitter out of the dark. The hand and cloth at lower right are handled more loosely, setting a change of pace against the finer modelling of the face.",
        ),
        dict(
            id="context", title_zh="从乔尔乔内到青年提香", title_en="From Giorgione to the Young Titian",
            text_zh="这幅肖像过去曾被归于乔尔乔内、帕尔马·韦基奥等威尼斯画家，后世研究逐渐倾向青年提香，约作于1512年前后。作品来自威尼斯格里马尼家族旧藏，1913年随阿尔特曼遗赠进入纽约大都会艺术博物馆。归属的变动本身也提示我们：威尼斯画派早期肖像的风格边界并不清晰。",
            text_en="Once assigned to Giorgione or Palma Vecchio and other Venetian painters, the portrait is now generally given to the young Titian around 1512. It comes from the Grimani family in Venice and entered The Metropolitan Museum of Art in New York with the Altman bequest in 1913. The shifting attribution itself reminds us how porous stylistic boundaries were among early Venetian portraitists.",
        ),
    ],
    "bellini-young-man": [
        dict(
            id="overview", title_zh="蓝色背景前的长发青年", title_en="A Long-Haired Youth against Blue",
            text_zh="一位年轻男子头戴黑色软帽，红褐色长发垂至双肩，身穿深色斗篷，在简洁的蓝色背景前稍稍侧身回望。画面只取胸部以上，人物神情沉静，帽檐与深色衣领把浅色的脸部衬得十分醒目。",
            text_en="A young man in a black cap, reddish-brown hair falling to his shoulders and a dark cloak turns slightly to look back against a plain blue background. Cropped at the chest, he holds a quiet expression while cap and dark collar make the pale face stand out clearly.",
        ),
        dict(
            id="visual", title_zh="轮廓、护墙与签名纸条", title_en="Silhouette, Parapet and Signature Slip",
            text_zh="蓝色背景不做任何景物装饰，人物的轮廓因此像剪影一样清晰；脸部由柔和的明暗塑造，鼻梁、嘴唇与长发边缘都保留利落的转折。画面下缘横着一段深色护墙，靠中间贴有一张小小的签名纸条，写着拉丁文 IOHANNES BELLINUS，这也是辨认作者的重要线索。",
            text_en="The blue ground contains no setting, so the sitter's outline reads almost like a silhouette; soft modelling shapes the face, while the nose, lips and long hair keep crisp turns. A dark parapet runs along the bottom, with a small signed slip near its centre reading IOHANNES BELLINUS in Latin, an important clue to authorship.",
        ),
        dict(
            id="context", title_zh="威尼斯肖像传统与布鲁克林收藏", title_en="Venetian Portraiture and the Brooklyn Panel",
            text_zh="作品通常归于威尼斯画派大师乔瓦尼·贝利尼，约作于1480年，今藏纽约布鲁克林博物馆。贝利尼一生创作了许多不具名市民与贵族肖像，常以护墙、签名纸条和简洁背景突出面容。画中人物的具体身份至今未知，这恰好让我们把注意力放回肖像形式本身：服饰、发型与目光如何传达身份与气质。",
            text_en="Generally attributed to the Venetian master Giovanni Bellini and dated to about 1480, the panel is now in the Brooklyn Museum in New York. Bellini produced many portraits of unnamed citizens and nobles, often using a parapet, a signed slip and a spare background to focus attention on the face. The sitter's identity remains unknown, which usefully returns attention to portraiture itself: how dress, hairstyle and gaze convey status and temperament.",
        ),
    ],
    "prophet-jeremiah": [
        dict(
            id="overview", title_zh="以手支颐的先知", title_en="A Prophet Resting His Head on His Hand",
            text_zh="耶利米坐在大理石宝座上，苍老的头颅低垂，一手支腮，另一只手搁在膝上，身体向前蜷曲。厚重的红袍从肩头垂下，露出里面金黄与赭色的衣袖；两位随侍般的人物隐在身后，整个姿态传达出沉重、哀伤与沉思。",
            text_en="Jeremiah sits on a marble throne, head bowed and resting on one hand, the other hand lying on his knee, his body curled forward. A heavy red mantle falls from his shoulder over golden-ochre sleeves. Two figures appear behind him, and the whole posture conveys weight, grief and deep thought.",
        ),
        dict(
            id="visual", title_zh="扭转的躯干与雕塑般的衣褶", title_en="A Twisted Torso and Sculptural Drapery",
            text_zh="先知的肩背宽阔，手臂、膝盖与脚踝形成几个强壮的转折，像一尊被放在建筑龛内的立像。明亮的黄袖、暗红披风与灰色长须彼此衬出体积，光影在布褶深处形成大幅暗面。背后的建筑框架与人物雕塑感相呼应，让沉坐的身体显得格外巨大。",
            text_en="The prophet's shoulders and back are broad, and arm, knee and ankles form powerful turns as though a monumental statue had been placed inside an architectural niche. Bright yellow sleeves, dark red mantle and grey beard define volume against each other, with deep shadow collecting in the folds. The architectural frame behind him echoes this sculptural presence, making the seated body seem immense.",
        ),
        dict(
            id="context", title_zh="西斯廷天顶画中的哀歌", title_en="Lamentation within the Sistine Ceiling",
            text_zh="《先知耶利米》是米开朗琪罗为梵蒂冈西斯廷礼拜堂天顶绘制的先知与女先知组像之一，天顶画整体完成于1508至1512年。耶利米在旧约传统中以哀叹耶路撒冷陷落著称，屈肘托腮的姿态因此常被读作忧思的化身。今天从地面仰望，仍能感到画家以巨大的尺度塑造人物心理。",
            text_en="The Prophet Jeremiah is one of the prophets and sibyls painted by Michelangelo on the ceiling of the Sistine Chapel in the Vatican, a cycle completed between 1508 and 1512. Jeremiah is known in the Hebrew Bible for lamenting the fall of Jerusalem, so the hand-to-cheek pose is often read as an image of sorrowful reflection. Seen from below, the figure still carries an enormous psychological scale.",
        ),
    ],
    "prophet-joel": [
        dict(
            id="overview", title_zh="低头诵读的约珥", title_en="Joel Reading from the Scroll",
            text_zh="约珥坐在高高的石座上，灰白头发，神情专注，双手展开一卷书页举在身前，像是正从卷上诵读。红色披风裹住肩膀，内里是蓝紫色长衣，一位随侍人物从座后探出。宝座下方斜放着一块写有 IOEL 的铭牌，直接点明先知身份。",
            text_en="Joel sits on a high stone throne, grey-haired and absorbed, holding an open scroll before him with both hands as though reading aloud. A red mantle wraps his shoulders over a blue-violet tunic, while an attendant peers from behind the seat. A tilted plaque beneath the throne reads IOEL, naming the prophet directly.",
        ),
        dict(
            id="visual", title_zh="卷轴的横向与身体的斜线", title_en="Horizontal Scroll and Diagonal Body",
            text_zh="展开的卷轴以一条明亮的横向带子穿过画面中段，双手紧握两端，把观者的目光锁在书页上。人物的头、肩与膝盖形成向下的斜线，与身后的雕像基座和建筑构件形成反差。红袍在左侧堆出宽阔皱褶，蓝紫内衣的冷色则让卷轴和面部更加突出。",
            text_en="The open scroll runs across the middle of the composition as a bright horizontal band; both hands grip its ends and hold the viewer's attention on the pages. Head, shoulders and knee form a downward diagonal against the pedestal and architectural elements behind. Broad red folds pool at the left, while the cool blue-violet undergarment makes scroll and face stand forward.",
        ),
        dict(
            id="context", title_zh="十二先知序列中的约珥", title_en="Joel among the Twelve Prophets",
            text_zh="约珥是米开朗琪罗西斯廷礼拜堂天顶画中十二位先知与女先知之一，属于1508至1512年间绘制的整体计划。旧约《约珥书》以蝗灾、哀告与应许为主题，画中把先知处理成沉浸在书卷里的学者型人物。铭牌、书卷与沉静的姿态共同让宗教人物带上了可亲近的人性。",
            text_en="Joel belongs to the sequence of twelve prophets and sibyls on Michelangelo's Sistine Chapel ceiling, painted as part of the programme between 1508 and 1512. The Book of Joel turns on plague, lament and promise, and here the prophet is presented as a scholar absorbed in his text. Plaque, scroll and quiet posture together give the sacred figure an approachable humanity.",
        ),
    ],
    "castelfranco-madonna": [
        dict(
            id="overview", title_zh="彼此沉默的神圣对话", title_en="A Sacred Conversation in Silence",
            text_zh="圣母玛利亚怀抱圣婴坐在画面中央的高台上，身披红色斗篷与绿色内衣。左侧站着身披盔甲、手持长矛的圣利贝拉莱，右侧是穿灰色会衣的圣方济各。两位圣徒并不彼此交谈，各自沉浸，视线朝向画外，使整个场景呈现出沉思而非戏剧性的安静。",
            text_en="Mary sits enthroned at the centre with the Christ Child, wrapped in a red mantle over a green tunic. At the left stands Saint Liberalis in armour with a long lance; at the right is Saint Francis in his grey habit. The saints do not address one another; each is absorbed and looks outward, giving the scene contemplative quiet rather than dramatic action.",
        ),
        dict(
            id="visual", title_zh="高台、红线与棋盘地面", title_en="High Throne, Red Boundary and Checkered Floor",
            text_zh="玛利亚的宝座异常高耸，垂直轴线把她的身影推入上方空间；绿色与红色的垂幔、座前纹章般的圆盾构成稳定的中心。盔甲冷硬的金属反光与方济各会衣朴素的灰褐色并置，左右形成两种不同的神圣气质。前景棋盘格地砖以清晰透视向人物收束，背后的红色矮墙又把近处建筑与远处有塔楼的风景分隔开来。",
            text_en="Mary's throne rises unusually high, its vertical axis lifting her figure into the upper space; green and red hangings and the circular emblem on the front stabilise the centre. The cold metallic sheen of the armour is set against the plain grey-brown habit of Francis, two different kinds of holiness on either side. A checkered floor converges towards the figures in clear perspective, while the low red wall behind separates the architectural foreground from a distant landscape of towers and fields.",
        ),
        dict(
            id="context", title_zh="故乡教堂的祭坛画", title_en="An Altarpiece for His Hometown Cathedral",
            text_zh="《卡斯特弗兰科圣母》是乔尔乔内少数归属与来源都较清楚的油画之一，约作于1503至1504年，由雇佣兵首领图齐奥·科斯坦佐为纪念早逝的儿子马泰奥而订制，原作位于意大利卡斯特弗兰科韦内托主教座堂。画作1972年失窃，后经追回并于2002至2003年修复；圣徒中身披盔甲者的具体身份也曾在圣利贝拉莱与圣尼卡西乌斯等说法之间讨论。",
            text_en="The Castelfranco Madonna is one of Giorgione's few paintings with a comparatively secure date and provenance, made around 1503–1504 for the condottiere Tuzio Costanzo in memory of his son Matteo, and it remains in the cathedral of Castelfranco Veneto. It was stolen in 1972, later recovered, and restored in 2002–2003. The identity of the armoured saint has also been discussed between Saint Liberalis and Saint Nicasius.",
        ),
    ],
    "bouguereau-rest": [
        dict(
            id="overview", title_zh="树荫下的片刻休憩", title_en="A Moment of Rest in the Shade",
            text_zh="一位年轻母亲坐在草地上，白色上衣与红色长裙在绿荫中十分醒目；幼儿窝在她怀里，伸手去够她递来的果子；另一个男孩枕着行囊在脚边熟睡。母亲抬眼望向画外，神情温柔而略带倦意，一家人安安静静地停留在树荫下。",
            text_en="A young mother sits on the grass, white blouse and red skirt vivid in the shade. A toddler nestles in her arms, reaching for the fruit she offers, while an older boy sleeps at her feet, his head on a bundle. She looks outward with a gentle, faintly weary stillness, and the family holds together quietly under the trees.",
        ),
        dict(
            id="visual", title_zh="金字塔构图与细腻笔触", title_en="Pyramidal Grouping and Polished Finish",
            text_zh="母亲的头部与两个孩子的身体组成稳定的三角形，睡着的男孩在底部横向展开，平衡了上方的直立形态。布格罗以极光滑的笔触塑造皮肤、布料和树叶，受光处柔和明亮，树荫中则交错着暖褐与暗绿。右侧树缝间隐约可见罗马圣彼得大教堂的穹顶，把私密的家庭场景与更远的世界轻轻连在一起。",
            text_en="The mother's head and the two children form a stable triangle, with the sleeping boy lying across the bottom to balance the upright figures above. Bouguereau models skin, cloth and leaves with exceptionally smooth brushwork; light falls softly on illuminated passages while warm browns and dark greens interlace in the shade. Through the trees at the right the dome of St. Peter's in Rome appears faintly, linking the intimate household scene to a wider world.",
        ),
        dict(
            id="context", title_zh="学院派理想与克利夫兰收藏", title_en="Academic Ideals and the Cleveland Canvas",
            text_zh="作品题为《休憩》（法文原名 Le Repos），也常被称为《母与子》，是法国学院派画家威廉-阿道夫·布格罗1879年的油画，现藏美国克利夫兰艺术博物馆。三角形的家庭构图让人联想到拉斐尔笔下的圣家族，而意大利农妇的衣着与远处的圣彼得穹顶则把道德与田园理想结合起来。当年作品直接由艺术家售予克利夫兰收藏家辛曼·赫尔布特，1915年入藏博物馆。",
            text_en="Titled Rest (French Le Repos) and also known as Mother and Children, this 1879 oil is by the French academic painter William-Adolphe Bouguereau and is now at the Cleveland Museum of Art. Its triangular family group recalls Raphael's Holy Family compositions, while the Italian peasant dress and the distant dome of St. Peter's join pastoral and moral ideals. The painting was bought directly from the artist by the Cleveland collector Hinman B. Hurlbut in 1879 and entered the museum in 1915.",
        ),
    ],
    "leonardo-self-portrait": [
        dict(
            id="overview", title_zh="阴影里的长须男子", title_en="A Long-Bearded Man in Shadow",
            text_zh="一位年长的男子占据画面中央，头戴黑色软帽，灰褐色长发与浓密长须垂在胸前，深色衣袍几乎与背景融为一体。他的脸略微转向一侧，蓝灰色眼睛望向观者，神情严肃、内敛，没有帽饰、手势或道具分散注意力。",
            text_en="An older man fills the centre of the panel, wearing a black cap with long grey-brown hair and a full beard falling over a dark robe that almost merges with the background. His face turns slightly aside, blue-grey eyes looking towards the viewer with a grave, inward expression; no ornament, gesture or attribute distracts attention.",
        ),
        dict(
            id="visual", title_zh="暗帽檐、皱纹与须发的层次", title_en="Dark Brim, Furrows and Hair",
            text_zh="黑色帽檐像一片阴影压住额头上方，使目光成为脸上最亮的部分。光线在鼻梁、眼窝、下唇与胡须的转折处留下柔和的明暗变化；长须由许多细微的亮线堆叠出体积，发丝边缘融入暗背景。整幅画色调克制，以灰、褐、暗红为主，仔细观察才能分辨须发内部的丰富层次。",
            text_en="The black brim presses over the forehead like a band of shadow, leaving the eyes among the brightest accents on the face. Light marks gentle transitions across the bridge of the nose, eye sockets, lower lip and beard; many fine pale strokes build the volume of the beard while the hair's edges dissolve into the dark ground. The palette stays restrained in greys, browns and dark red, and only close looking reveals the richness within the hair.",
        ),
        dict(
            id="context", title_zh="一件归属仍待讨论的列奥纳多肖像", title_en="A Leonardo Attribution Still Under Discussion",
            text_zh="这幅油画于2009年前后在意大利南部卢卡尼亚地区公布，被研究者尼古拉·巴尔巴泰利等人提出归于列奥纳多·达·芬奇名下，支持者以风格细节与颜料、材料分析作为论据。但这一归属并未获得学界一致接受，许多艺术史家仍持保留意见。把它放进美术馆正好提供了一个讨论的起点：面对一幅声称是名家的作品，我们应当如何区分视觉印象、技术检测与公开论证？",
            text_en="This oil portrait was made public in southern Italy's Lucania around 2009 and proposed as a work by Leonardo da Vinci by researcher Nicola Barbatelli and others, with supporters citing stylistic details and analyses of pigments and materials. The attribution is not universally accepted, and many art historians remain sceptical. Including it in the museum offers a starting point for discussion: when a painting is claimed for a famous master, how should we distinguish visual impression, technical testing and public argument?",
        ),
    ],
    "bridge-at-moret": [
        dict(
            id="overview", title_zh="石桥、红屋顶与日常流水", title_en="Stone Bridge, Red Roofs and Everyday Water",
            text_zh="画面俯看莫雷叙卢安小镇：一座多孔石桥从左下斜向中央，桥后挤着白墙红顶的房屋和一座教堂塔楼，右侧高高立着几株白杨。前景是洛安河的水面，倒映着天空与沿岸建筑；淡蓝天空中点缀着松散的云。日常街景在晴朗空气中显得轻快安宁。",
            text_en="The view looks across the town of Moret-sur-Loing: a stone bridge with several arches runs from the lower left towards the centre, white houses with red roofs and a church tower crowding behind it, tall poplars standing at the right. The Loing fills the foreground, reflecting sky and riverside buildings, while loose clouds dot a pale blue sky. The everyday townscape feels light and tranquil in clear air.",
        ),
        dict(
            id="visual", title_zh="碎笔、冷暖与水面反光", title_en="Broken Touches, Warm-Cool Contrast and Reflections",
            text_zh="房屋墙面并非平涂，而是由蓝灰、淡紫与乳白的短笔触并置而成，屋檐和瓦顶则用暖红、赭橙点出亮点，与冷色天空形成对比。水面横向铺开，同样的碎笔在波纹中被拉长、打散，使天空和房屋的倒影随之摇曳。桥拱的斜线把视线带入小镇内部，而白杨的竖向笔触又让画面重新站直。",
            text_en="Walls are not flat planes but adjacent touches of blue-grey, pale violet and cream, while eaves and tile roofs flicker with warm red and ochre against the cool sky. Across the water horizontal strokes lengthen and break apart, making reflections of sky and houses tremble in the ripples. The diagonals of the bridge lead the eye into the town, and the vertical touches of the poplars steady the composition again.",
        ),
        dict(
            id="context", title_zh="西斯莱与莫雷的河岸", title_en="Sisley and the Banks of the Loing",
            text_zh="英国出身、长期活跃于法国的印象派画家阿尔弗雷德·西斯莱自1880年代定居莫雷叙卢安，反复描绘洛安河、石桥和周边村落，直到1899年去世。这幅1893年的《莫雷桥》今藏巴黎奥赛博物馆，是他成熟时期以重复母题研究光色变化的代表。与他在别处描绘的洪水或阴天版本相比，此画以清澈的天光展现同一地点的另一种情绪。",
            text_en="Alfred Sisley, an Impressionist of English birth long active in France, settled at Moret-sur-Loing in the 1880s and repeatedly painted the Loing, its bridge and neighbouring villages until his death in 1899. The Bridge at Moret, dated 1893 and now in the Musée d'Orsay in Paris, belongs to this mature study of a recurring motif under changing light and colour. Compared with flood or overcast versions painted elsewhere, this canvas shows the same place in a different mood of clear daylight.",
        ),
    ],
    "torment-of-saint-anthony": [
        dict(
            id="overview", title_zh="被群魔托起的圣安东尼", title_en="Saint Anthony Lifted by a Swarm of Demons",
            text_zh="隐修圣人安东尼身穿深色长袍，白须垂胸，被一大群畸形恶魔托举在半空。怪物们长着鳞片、鳍、角与翅膀，有的像鱼鸟，有的像爬虫，从四周扭结着把圣人围在中间。圣安东尼神情克制，目光内敛，下方是岩石、河流与远山，辽阔风景与空中骚动形成奇异的对照。",
            text_en="The hermit saint Anthony, robed in dark cloth with a white beard, is lifted into the air by a swarm of grotesque demons. Scaled, finned, horned and winged, the creatures mix fish, bird and reptile features and twist around the saint from every side. Anthony stays restrained, his gaze inward; below lie rocks, a river and distant hills, setting vast calm landscape against the turmoil in the air.",
        ),
        dict(
            id="visual", title_zh="旋涡般的群像与想象生物", title_en="Whirling Group and Invented Creatures",
            text_zh="恶魔们的肢体、尾巴与翅膀组成一个近乎圆形的旋涡，把圣安东尼包在中心，重心悬在画面中上部。鳞片、羽毛与褶皱都用细密笔线刻画，红、赭、暗绿等土色使怪物显得既怪诞又带动物般的真实感。下方风景以较平的蓝绿处理，岩壁、河道与小船细节相对简略，衬托出上方群像的复杂密度。",
            text_en="Limbs, tails and wings coil into an almost circular vortex around Anthony, suspending the centre of gravity in the upper half of the panel. Scales, feathers and folds are described with fine close strokes, and earth colours of red, ochre and dark green give the monsters an uncanny, animal-like reality. The landscape below is painted in flatter blues and greens, with rocks, river and a small boat summarised to set off the dense complexity above.",
        ),
        dict(
            id="context", title_zh="米开朗琪罗最早的绘画", title_en="Michelangelo's Earliest Painting",
            text_zh="作品约作于1487至1488年，通常被认为是米开朗琪罗现存最早的绘画，灵感来自德国版画家马丁·尚高尔的同名版画。少年米开朗琪罗没有照搬版画的黑白线条，而是把怪物重新组织并赋予色彩与质感。画作曾长期被归入吉兰达约作坊，2008年经纽约大都会艺术博物馆清理与研究后普遍归于米开朗琪罗，随后由沃思堡金贝尔艺术博物馆收藏；仍有少数学者持谨慎保留的态度。",
            text_en="Dated to about 1487–1488, this panel is usually regarded as Michelangelo's earliest surviving painting, inspired by Martin Schongauer's engraving of the same subject. The young Michelangelo did not simply copy the print's lines but reorganised the demons and gave them colour and texture. Long assigned to the workshop of Ghirlandaio, it was cleaned and studied at The Metropolitan Museum of Art in New York in 2008, widely attributed to Michelangelo, and acquired by the Kimbell Art Museum in Fort Worth; a few scholars remain more cautious.",
        ),
    ],
    "battledore-shuttlecock": [
        dict(
            id="overview", title_zh="球拍举起的瞬间", title_en="The Moment the Racket Rises",
            text_zh="室内四个人物共同参与一场轻松的游戏：中央白衣女子侧身举起球拍，视线追向画面上方；左侧女孩抬手回应，右侧坐着的人物抱着孩子。画题中的 Battledore and Shuttlecock 指早期的板羽球游戏，球拍与羽毛球是其核心道具。人物关系保持开放，不必把她们猜成某个确定的家庭故事；先观察四个人如何通过视线、动作与间距连在一起。",
            text_en="Four people share an indoor game: the woman in white raises a battledore and follows its flight, a girl answers with a lifted hand, and a seated figure holds a child. The title names an early racket-and-shuttlecock pastime. Their exact relationships need not be invented; begin with the way gaze, gesture and spacing connect the four figures across the room.",
        ),
        dict(
            id="visual", title_zh="白衣、地砖与室内透视", title_en="White Dresses, Tiles and Interior Perspective",
            text_zh="几组白色衣裙并不相同：球拍旁的薄纱、左侧较直的裙身与右侧柔软的织物各有边缘和阴影，褐色软垫与门口暗部把它们从背景中分出。地面方砖形成向室内退去的斜线，柱廊、门框和家具则建立纵横方向。试试从最近的一块砖看向远处门洞，空间的深度并不只靠人物大小，还来自这些建筑线条的汇聚。",
            text_en="The white textiles are not treated as one flat shape: gauzy sleeves, straighter skirts and softer folds each carry distinct edges and shadows, while ochre upholstery and the dark doorway separate them from the wall. Floor tiles run diagonally into the room as columns, door frames and furniture set cross-directions. Follow a nearby tile toward the distant doorway: architectural convergence, as much as figure scale, creates the interior's depth.",
        ),
        dict(
            id="context", title_zh="从板羽球到现代羽毛球", title_en="From Battledore to Badminton",
            text_zh="板羽球用浅色木框球拍击打带羽毛的 shuttlecock，是现代羽毛球运动的历史前身之一；它也常出现在近代欧洲室内与郊游题材绘画中。此幅本地数字文件的文件名只提供了画题，现有资料不足以可靠确认作者、年代和馆藏。展签因此保留“归属及年代待核验”，赏析仅讨论可以直接看见的服饰、动作和空间，并把图像来源核验列为后续工作。",
            text_en="Battledore and shuttlecock, played with a light racket and feathered projectile, is one of the historical antecedents of badminton and also appears in European scenes of domestic and outdoor recreation. The local file supplies a title but not enough reliable evidence for an attribution, date or collection. The label therefore marks these points as under review; this reading stays with visible clothing, movement and space while source verification remains outstanding.",
        ),
    ],
    "sonja-knips": [
        dict(
            id="overview", title_zh="暗影中的粉色肖像", title_en="A Pink Portrait against Shadow",
            text_zh="索尼娅·克尼普斯坐在画面右侧，浅粉色长裙向左下方铺开，上方的花枝从画边伸入。她的脸、立领和胸前衣料细节最清晰，裙摆则以较长的笔触顺着身体与座椅的方向展开。一只手靠近腰间，另一只手握着一块醒目的红色物品。先从这块红色与面部的视线出发，再看画家如何把近处的清晰和远处的放松并置。",
            text_en="Sonja Knips sits at the right, her pale-pink dress spreading toward the lower left while flowering branches enter from above. Her face, standing collar and bodice carry the sharpest description; longer strokes open out through the skirt. One hand rests near her waist and the other holds a small but insistent red accent. Start with that accent and her gaze, then notice the contrast between close description and looser surrounding paint.",
        ),
        dict(
            id="visual", title_zh="华丽衣料与凝视的平衡", title_en="Balancing Sumptuous Cloth and a Direct Gaze",
            text_zh="深色背景占去画面的大半，却没有成为空白的配角：左侧冷暖交叠的暗色把裙子推向亮处，右上方花朵则在面部周围形成较细的节奏。画家的处理重点并不平均分配，目光、鼻唇和手部比宽大裙摆更清晰，让观者先遇到人物，再回到衣饰的丰富质感。粉红色的明度很高，但灰调使其没有脱离整幅画的沉着气氛。",
            text_en="The dark ground fills much of the canvas but is no inert backdrop: layered cool and warm notes at the left push the dress forward, while blossoms set a finer rhythm around the head above right. Detail is not distributed evenly. Eyes, nose, lips and hands are more closely described than the broad skirt, so the sitter is encountered before the ornament. The pink is luminous yet greyed enough to remain within the portrait's restrained atmosphere.",
        ),
        dict(
            id="context", title_zh="分离派前夕的克里姆特", title_en="Klimt before the Secession",
            text_zh="古斯塔夫·克里姆特于1898年画下这幅索尼娅·克尼普斯肖像，作品现由维也纳美景宫收藏。它作于维也纳分离派成立之后不久、克里姆特著名“金色风格”形成之前，仍能看到19世纪末社会肖像的体态与华服，也显示了疏松笔触和图案化背景带来的变化。将它与克里姆特后来的肖像比较，可以观察平面装饰性如何逐步增强，而不必把这幅早期作品直接归入金色时期。",
            text_en="Gustav Klimt painted this portrait of Sonja Knips in 1898; the work is held by the Belvedere in Vienna. Made shortly after the Vienna Secession's formation and before Klimt's best-known golden manner, it retains the bearing and sumptuous dress of a late nineteenth-century society portrait while looser strokes and a pattern-like ground signal change. Compare it with later portraits to see flattened ornament increase without assigning this earlier work itself to the golden period.",
        ),
    ],
    "antony-cleopatra": [
        dict(
            id="overview", title_zh="帘幕内外的相遇", title_en="A Meeting across the Curtains",
            text_zh="画面把埃及王后克里奥帕特拉与罗马将军安东尼放在两种空间里：她斜倚在装饰华丽的船舱中，白色长袍顺着躺椅展开；安东尼身披白衣，站在外侧临水的一边。两人的视线越过帘幕与船舷相接，周围随从、乐手和船工让这场相遇带有公开仪式的气氛。先分别找出主角，再观察他们之间的距离如何成为叙事的一部分。",
            text_en="Cleopatra and the Roman general Antony occupy contrasting spaces: she reclines inside an opulent barge, her white drapery continuing along the couch, while he stands at the water's edge outside. Their gazes cross curtains and rail as attendants, musicians and boatmen give the encounter a public, ceremonial character. Locate the two principals first, then consider how the space between them becomes part of the story.",
        ),
        dict(
            id="visual", title_zh="织物构成的舞台", title_en="A Stage Made of Drapery",
            text_zh="厚重帷幕从上方垂落并在两侧扎起，像剧场幕布一样把中央场面框住。褐色织物的纵向褶皱与人物衣袍的白色曲线相互对照，豹纹、花环、镶嵌和金属器表面提供密集的小尺度节奏。外侧的水色与天空较清冷，衬出船舱的暖金。观看时可以比较：画面让多少细节服务奢华，又用多少留白般的亮色让两位主角仍然清楚。",
            text_en="Heavy curtains drop from above and knot back at either side, framing the scene like a theatre. Their vertical brown folds answer the pale curves of the figures' robes, while leopard pattern, garlands, inlay and metalwork supply a finer ornamental rhythm. Cooler blues of water and sky outside set off the cabin's warm gold. Notice which details build opulence, and which broad light accents keep the two principals legible amid it.",
        ),
        dict(
            id="context", title_zh="维多利亚时代的历史想象", title_en="A Victorian Vision of Antiquity",
            text_zh="英国画家劳伦斯·阿尔玛-塔德玛在1883年创作《安东尼与克里奥帕特拉的会面》，以古代地中海历史为题材。作品依据古典故事展开，但舟船布置、服饰和室内陈设属于19世纪画家对古代世界的视觉重构，不是一张历史现场的记录。把它当作历史画来欣赏时，可以同时追问：哪些元素建立考古般的真实感，哪些元素又在组织一场为当时观众设计的戏剧化观看。",
            text_en="The British painter Lawrence Alma-Tadema made The Meeting of Antony and Cleopatra in 1883, returning to the ancient Mediterranean for its subject. The picture develops a classical story, but its vessel, dress and furnishings are a nineteenth-century visual reconstruction rather than a record of the historical event. Read it as history painting by asking both which details create an archaeologically inflected sense of authenticity and which stage an opulent spectacle for a Victorian audience.",
        ),
    ],
})

works = [
    dict(id="starry-night", mesh="StarryNight", title_zh="星月夜", title_en="The Starry Night",
         artist_zh="文森特·梵高", artist_en="Vincent van Gogh", year="1889",
         collection="纽约现代艺术博物馆 MoMA", source_url="https://www.moma.org/collection/works/79802",
         filename="Van_Gogh_-_Starry_Night_-_Google_Art_Project.jpg", image="starry-night.jpg",
         color="#466da3", camera=[0, 3.0, -13.3], target=[0, 3.05, -19.66],
         lesson_zh="天空的运动与小镇的宁静如何彼此对照？观察最亮的星、最暗的树与最深的空间层次。",
         lesson_en="How does the moving sky contrast with the quiet village? Compare its brightest stars, darkest trees and layered depth.",
         quiz_index=0),
    dict(id="mona-lisa", mesh="MonaLisa", title_zh="蒙娜丽莎", title_en="Mona Lisa",
         artist_zh="列奥纳多·达·芬奇", artist_en="Leonardo da Vinci", year="约 1503–1519",
         collection="巴黎卢浮宫", source_url="https://www.louvre.fr/en/explore/the-palace/from-the-palace/mona-lisa",
         filename="TheMonaLisa.jpg", image="mona-lisa.jpg", color="#9a7450",
         camera=[-5.68, 2.9, -15.4], target=[-5.68, 3.05, -19.66],
         lesson_zh="寻找视线、手势与山水远景之间的关系。人物并没有与背景分离，环境同样参与叙事。",
         lesson_en="Follow the gaze, hands and distant landscape. The setting is part of the portrait's story, not a separate backdrop."),
    dict(id="pissarro-garden", mesh="PissarroGarden", title_zh="蓬图瓦兹的花园", title_en="The Garden of the Mathurins, Pontoise",
         artist_zh="卡米耶·毕沙罗", artist_en="Camille Pissarro", year="1877",
         collection="印象派与日常风景", source_url=None, filename="GardenOfLesMathurinsAtPontoise.jpg",
         image="pissarro-garden.jpg", color="#8a9c73", camera=[5.86, 2.9, -15.4], target=[5.86, 3.05, -19.66],
         lesson_zh="从前景的花园走向远处建筑，说一说光线如何穿过不同层次的空间。",
         lesson_en="Move from the garden toward the buildings and observe how light connects different planes of space."),
    dict(id="last-supper", mesh="LastSupper", title_zh="最后的晚餐", title_en="The Last Supper",
         artist_zh="列奥纳多·达·芬奇", artist_en="Leonardo da Vinci", year="约 1495–1498",
         collection="米兰恩宠圣母教堂", source_url="https://cenacolovinciano.org/en/the-museum/the-work-of-art/",
         filename="LastSupper.jpg", image="last-supper.jpg", color="#ab977a",
         camera=[-7.96, 2.9, -4.19], target=[-13.38, 3.0, -4.19],
         lesson_zh="沿着透视消失线找到画面中心，再观察人物姿态如何形成一组组叙事节奏。",
         lesson_en="Follow the perspective lines to the central figure, then observe the rhythm of gestures among the groups."),
    dict(id="annunciation", mesh="Annunciation", title_zh="天使报喜", title_en="Annunciation",
         artist_zh="列奥纳多·达·芬奇", artist_en="Leonardo da Vinci", year="约 1472–1476",
         collection="佛罗伦萨乌菲兹美术馆", source_url="https://www.uffizi.it/en/artworks/annunciation-leonardo",
         filename="Annunciation.jpg", image="annunciation.jpg", color="#73816b",
         camera=[-7.96, 2.9, 5.78], target=[-13.38, 3.0, 5.78],
         lesson_zh="比较人物、庭院与远山三个空间层次，找出用来建立深度的物体和视线。",
         lesson_en="Compare the figures, courtyard and distant mountains. Which objects and sight lines establish depth?"),
    dict(id="lady-ermine", mesh="LadyErmine", title_zh="抱银鼠的女子", title_en="Lady with an Ermine",
         artist_zh="列奥纳多·达·芬奇", artist_en="Leonardo da Vinci", year="约 1489–1491",
         collection="克拉科夫恰尔托雷斯基博物馆", source_url="https://mnw.art.pl/",
         filename="Lady with an Ermine.jpg", image="lady-ermine.jpg", color="#74664e",
         camera=[7.96, 2.9, -8.37], target=[13.38, 3.0, -8.37],
         lesson_zh="观察人物的肩、头与银鼠分别朝向哪里。不同方向怎样让静态肖像充满动势？",
         lesson_en="Compare the directions of the sitter's shoulders, head and the ermine. How do they animate a still portrait?"),
    dict(id="portrait-musician", mesh="PortraitMusician", title_zh="音乐家肖像", title_en="Portrait of a Musician",
         artist_zh="列奥纳多·达·芬奇", artist_en="Leonardo da Vinci", year="约 1483–1487",
         collection="米兰盎博罗削图书馆", source_url="https://www.ambrosiana.it/en/",
         filename="Portrait of a Musician.jpg", image="portrait-musician.jpg", color="#7b7557",
         camera=[7.96, 2.9, 5.73], target=[13.38, 3.0, 5.73],
         lesson_zh="留意乐谱、目光与明暗交界。画家如何用一个动作提示人物的身份？",
         lesson_en="Notice the score, gaze and changing light. How does one gesture reveal something about this person?"),
    dict(id="ginevra-de-benci", mesh="GinevraDeBenci", title_zh="吉内薇拉·班琪", title_en="Ginevra de' Benci",
         artist_zh="列奥纳多·达·芬奇", artist_en="Leonardo da Vinci", year="约 1474–1478",
         collection="华盛顿国家美术馆", source_url="https://www.nga.gov/collection/highlights/da-vinci-ginevra-de-benci.html",
         filename="Ginevra de ’ Benci.jpg", image="ginevra-de-benci.jpg", color="#6a5a3c",
         camera=[-10.22, 2.9, -14.9], target=[-10.22, 3.0, -19.66],
         lesson_zh="比较人物身后的杜松丛与右侧远景：哪一部分让肖像更接近，哪一部分把空间推远？",
         lesson_en="Compare the juniper thicket behind the sitter with the distance at the right: which brings her close, and which opens space?"),
    dict(id="madonna-carnation", mesh="MadonnaCarnation", title_zh="康乃馨圣母", title_en="Madonna of the Carnation",
         artist_zh="列奥纳多·达·芬奇", artist_en="Leonardo da Vinci", year="约 1478–1480",
         collection="慕尼黑老绘画陈列馆", source_url=None,
         filename="Madonna mit der Nelke.jpg", image="madonna-carnation.jpg", color="#5e6660",
         camera=[10.67, 2.9, -14.9], target=[10.67, 3.05, -19.66],
         lesson_zh="找到母子手指与康乃馨相遇的地方，再看窗外的山景如何与室内人物拉开距离。",
         lesson_en="Find where the hands meet the carnation, then see how the mountain view beyond the window distances the room."),
    dict(id="titian-portrait", mesh="TitianPortrait", title_zh="一位男子的肖像", title_en="Portrait of a Man",
         artist_zh="提香（提齐亚诺·韦切利奥）", artist_en="Titian (Tiziano Vecellio)", year="约 1512",
         collection="纽约大都会艺术博物馆", source_url=None,
         filename="Portrait of a Man.jpg", image="titian-portrait.jpg", color="#65503b",
         camera=[8.8, 2.9, 15.93], target=[13.38, 3.05, 15.93],
         lesson_zh="观察光从哪一侧照到脸上，又如何在暗背景里只用白色衣领和红发把人物托出来。",
         lesson_en="Trace the light across the face, and see how the white collar and red hair alone lift the sitter from the dark."),
    dict(id="bellini-young-man", mesh="BelliniYoungMan", title_zh="青年男子肖像", title_en="Portrait of a Young Man",
         artist_zh="乔瓦尼·贝利尼", artist_en="Giovanni Bellini", year="约 1480",
         collection="纽约布鲁克林博物馆", source_url="https://www.brooklynmuseum.org/objects/34320",
         filename="Portrait of a Young Man.jpg", image="bellini-young-man.jpg", color="#55657a",
         camera=[8.8, 2.9, -14.23], target=[13.38, 3.05, -14.23],
         lesson_zh="看看人物轮廓怎样从蓝色背景中分离出来，再在画面下缘找到那行签名。",
         lesson_en="See how the silhouette separates from the blue ground, then find the signature slip along the lower edge."),
    dict(id="prophet-jeremiah", mesh="ProphetJeremiah", title_zh="先知耶利米", title_en="The Prophet Jeremiah",
         artist_zh="米开朗琪罗·博纳罗蒂", artist_en="Michelangelo Buonarroti", year="约 1511–1512",
         collection="梵蒂冈西斯廷礼拜堂", source_url="https://www.museivaticani.va/content/museivaticani/en/collezioni/musei/cappella-sistina.html",
         filename="Jeremiah.jpg", image="prophet-jeremiah.jpg", color="#b27a53",
         camera=[-8.8, 2.9, -9.41], target=[-13.38, 3.05, -9.41],
         lesson_zh="模仿先知的姿态看他的重心落在哪里，再想想为什么支着头会被读作哀伤。",
         lesson_en="Follow the prophet's posture to see where his weight rests, then ask why a hand on the cheek reads as grief."),
    dict(id="prophet-joel", mesh="ProphetJoel", title_zh="先知约珥", title_en="The Prophet Joel",
         artist_zh="米开朗琪罗·博纳罗蒂", artist_en="Michelangelo Buonarroti", year="约 1508–1512",
         collection="梵蒂冈西斯廷礼拜堂", source_url="https://www.museivaticani.va/content/museivaticani/en/collezioni/musei/cappella-sistina.html",
         filename="Joel.jpg", image="prophet-joel.jpg", color="#8d6a55",
         camera=[-8.8, 2.9, -17.43], target=[-13.38, 3.05, -17.43],
         lesson_zh="沿着展开的卷轴看人物的手与目光，再找一找宝座下方的名字铭牌。",
         lesson_en="Follow the open scroll through the prophet's hands and eyes, then find the name plaque below his throne."),
    dict(id="castelfranco-madonna", mesh="CastelfrancoMadonna", title_zh="卡斯特弗兰科圣母", title_en="Castelfranco Madonna",
         artist_zh="乔尔乔内", artist_en="Giorgione", year="约 1503–1504",
         collection="意大利卡斯特弗兰科韦内托主教座堂", source_url="https://www.museocasagiorgione.it/",
         filename="Madonna Enthroned with the Child between St. Francis and St. Libera.jpg", image="castelfranco-madonna.jpg", color="#8f5b4d",
         camera=[-3.2, 2.9, 14.9], target=[-3.2, 3.05, 19.66],
         lesson_zh="比较两侧圣徒——盔甲与粗布会衣——各自的姿态，找出画面中那条分隔近景与远山的红色矮墙。",
         lesson_en="Compare the two saints, armour against rough habit, and find the low red wall that divides foreground from landscape."),
    dict(id="bouguereau-rest", mesh="BouguereauRest", title_zh="休憩", title_en="Rest",
         artist_zh="威廉-阿道夫·布格罗", artist_en="William-Adolphe Bouguereau", year="1879",
         collection="克利夫兰艺术博物馆", source_url="https://www.clevelandart.org/art/1915.722",
         filename="Rest.jpg", image="bouguereau-rest.jpg", color="#6f6a49",
         camera=[8.8, 2.9, -3.58], target=[13.38, 3.0, -3.58],
         lesson_zh="找出母亲与两个孩子组成的三角形，再留意右侧树缝之间露出的是哪一座建筑。",
         lesson_en="Find the triangle formed by mother and children, then identify the building glimpsed between the trees at the right."),
    dict(id="leonardo-self-portrait", mesh="LeonardoSelfPortrait", title_zh="自画像（归属存疑）", title_en="Self Portrait (disputed attribution)",
         artist_zh="列奥纳多·达·芬奇（归属存疑）", artist_en="Attributed to Leonardo da Vinci", year="约 1505–1510",
         collection="私人收藏，归属仍待讨论", source_url=None,
         filename="Self Portrait.jpg", image="leonardo-self-portrait.jpg", color="#4b3e34",
         camera=[-8.8, 2.9, -14.18], target=[-13.38, 3.05, -14.18],
         lesson_zh="比较黑帽、胡须与暗背景之间的明暗关系，并思考：一件作品被说成是名家手笔时，需要哪些证据？",
         lesson_en="Compare the darks of cap, beard and background, then ask what evidence is needed before calling a work autograph."),
    dict(id="bridge-at-moret", mesh="BridgeAtMoret", title_zh="莫雷桥", title_en="The Bridge at Moret",
         artist_zh="阿尔弗雷德·西斯莱", artist_en="Alfred Sisley", year="1893",
         collection="巴黎奥赛博物馆", source_url=None,
         filename="TheBridgeAtMoret.jpg", image="bridge-at-moret.jpg", color="#6f8cb0",
         camera=[-8.6, 2.9, 15.93], target=[-13.38, 3.0, 15.93],
         lesson_zh="看屋顶的暖红与天空的冷蓝如何相互映衬，再观察水面的碎笔怎样把桥和房屋打散。",
         lesson_en="See how warm red roofs answer the cool blue sky, then watch broken strokes loosen bridge and houses in the water."),
    dict(id="torment-of-saint-anthony", mesh="TormentOfSaintAnthony", title_zh="圣安东尼的折磨", title_en="The Torment of Saint Anthony",
         artist_zh="米开朗琪罗·博纳罗蒂", artist_en="Michelangelo Buonarroti", year="约 1487–1488",
         collection="沃思堡金贝尔艺术博物馆", source_url="https://www.kimbellart.org/",
         filename="TheTormentOfSaintAnthony.jpg", image="torment-of-saint-anthony.jpg", color="#7c7a62",
         camera=[8.8, 2.9, -17.53], target=[13.38, 3.05, -17.53],
         lesson_zh="找出群魔围成的圆形旋涡，对比圣安东尼的静止与周围怪物的扭动。",
         lesson_en="Find the circular swirl of demons and contrast Anthony's stillness with the twisting creatures around him."),
    dict(id="battledore-shuttlecock", mesh="BattledoreShuttlecock", title_zh="板羽球游戏", title_en="Battledore and Shuttlecock",
         artist_zh="作者归属待核验", artist_en="Attribution under review", year="年代待核验",
         collection="作者、年代与馆藏信息待核验", source_url=None,
         filename="BattledoreShuttlecock.jpg", image="battledore-shuttlecock.jpg", color="#aaa695",
         camera=[-9.6, 2.9, 14.9], target=[-9.6, 3.05, 19.66],
         lesson_zh="沿着地砖寻找室内空间的深度，再比较四个人物的动作、视线与明暗层次。",
         lesson_en="Follow the floor tiles into the room, then compare the four figures' gestures, gazes and tonal contrasts."),
    dict(id="sonja-knips", mesh="SonjaKnips", title_zh="索尼娅·克尼普斯肖像", title_en="Portrait of Sonja Knips",
         artist_zh="古斯塔夫·克里姆特", artist_en="Gustav Klimt", year="1898",
         collection="维也纳美景宫奥地利画廊", source_url="https://sammlung.belvedere.at/",
         filename="SonjaKnips.jpg", image="sonja-knips.jpg", color="#b5828c",
         camera=[9.6, 2.9, 14.9], target=[9.6, 3.05, 19.66],
         lesson_zh="找出画面中最小却最醒目的红色细节，再比较面部、衣料与深色背景的不同画法。",
         lesson_en="Find the smallest but most insistent red accent, then compare the handling of face, fabric and dark ground."),
    dict(id="antony-cleopatra", mesh="AntonyCleopatra", title_zh="安东尼与克里奥帕特拉的会面", title_en="The Meeting of Antony and Cleopatra",
         artist_zh="劳伦斯·阿尔玛-塔德玛", artist_en="Lawrence Alma-Tadema", year="1883",
         collection="馆藏信息待核验", source_url=None,
         filename="antony.jpg", image="antony-cleopatra.jpg", color="#9a7b52",
         camera=[3.2, 2.9, 14.9], target=[3.2, 3.05, 19.66],
         lesson_zh="从帷幕两侧分别寻找两位主角，观察织物、视线与冷暖色彩怎样连接他们。",
         lesson_en="Find both principals beyond the curtains and see how drapery, gazes and warm–cool colour connect them."),
]
for art in works:
    art["appreciation"] = {"sections": copy.deepcopy(appreciations[art["id"]])}
    art["asset"] = f"/media/images/{art.pop('filename')}"
    art["rights_status"] = "original_public_domain_digital_source_pending"
    art["rights_zh"] = "原作为公共领域；本地数字图像的来源及复制授权尚待核验，仅限本地项目演示。"
    art["rights_en"] = "The original artwork is public domain. The source and reproduction rights of this local digital file still require verification; local demonstration only."
    art["image"] = f"/artilus/paintings/{art['image']}"
    shutil.copy2(repo / "images" / Path(art["asset"]).name, source / "paintings" / Path(art["image"]).name)

payload = {
    "project": {
        "name": "Artilus",
        "tagline_zh": "让名画，成为可以走进的世界",
        "tagline_en": "Step inside a painting. Discover a new way to learn.",
        "description_zh": "Artilus 将艺术观察、三维探索与再创作连成一条学习旅程。这里不仅有作品可看，还有空间可走、问题可想、世界可创造。",
        "description_en": "Artilus connects close looking, spatial exploration and creative reinterpretation in one interactive learning journey.",
    },
    "artworks": works,
    "chapters": chapters,
    "quiz": starry["quiz"],
    "scenes": {
        "gallery": {
            "model": "/artilus/assets/gallery.glb", "poster": "/artilus/assets/gallery-poster.png",
            "blender": "/media/Portal/assets/artilus/museum.blend",
            "source": "Original Blender scene, authored for Artilus; not a surveyed Louvre reconstruction.",
        },
        "world": {
            "model": "/artilus/assets/world.glb", "poster": "/artilus/assets/world-poster.png",
            "blender": "/media/Portal/assets/artilus/starry-world.blend",
            "video": "/artilus/assets/starry-world.mp4",
            "webm": "/artilus/assets/starry-world.webm",
            "source": "Original Blender reinterpretation with the local public-domain painting as reference; not a TripoSplat result.",
        },
    },
    "bounds": {"x": 12.65, "z": 18.45},
    "benches": [
        {"x": -4, "z": -1, "width": 1.7, "depth": 4.1},
        {"x": 4, "z": -1, "width": 1.7, "depth": 4.1},
        {"x": -4, "z": 9.5, "width": 1.7, "depth": 4.1},
        {"x": 4, "z": 9.5, "width": 1.7, "depth": 4.1},
    ],
}
text = json.dumps(payload, ensure_ascii=False, indent=2) + "\n"
(source / "curated.json").write_text(text, encoding="utf-8")
(portal / "backend" / "app" / "data" / "artilus.json").write_text(text, encoding="utf-8")
print(f"Exported {len(works)} artworks, {len(chapters)} chapters and {len(starry['quiz'])} quiz questions.")
