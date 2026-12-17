"""第四章 16《层级分类（Hierarchical Classification）》：正文由 build_cookbook_notebooks.py 生成到 04_实战指南/。"""
from notebook_support import code, md

TITLE = "层级分类（Hierarchical Classification）"
DOC = "cookbooks/hierarchical_classification"
FILENAME = "16_层级分类"
STRUCTURE = [
    "| 0. 准备 | 安装库、配置客户端、连通性测试、离线示例 | — |",
    "| 1. 一棵三级商品树 | 树结构、路径的写法、路径分 | 17 个叶子 |",
    "| 2. 贪心下行 | 每层只在兄弟节点里选一次，选概率最高的往下走 | 3 件商品 |",
    "| 3. 束搜索（K=2） | 每层保留路径分最高的两条路径；用一件商品演示贪心选错、束搜索选对 | 同 3 件商品 |",
]
CALLS = "18 次实验请求（贪心 9 次，束搜索 9 次）；另有 1 次连通性检查"

CELLS = [
md("""---

# 1. 层级分类（Hierarchical Classification）

类别很多时，一次从几百个叶子里直接选，选项又多又难区分。层级分类把它拆成几步：**每一步只在同一个节点的几个子节点里选**。

- **贪心下行**：从根开始，对当前节点的子节点问一次 `Choice`，选概率最高的子节点往下走，直到叶子。第一步选错就没有机会回头；
- **束搜索**：每一层保留路径分最高的 K 条路径，下一层把它们各自往下扩一步，最后取路径分最高的一条叶子。

官方在专利、商品、医学主题词这三棵很大的树上做层级分类；这里用一棵三级的中文商品树，只保留算法本身。
第三件商品的离线示例是特意构造的：**贪心会选错，束搜索能选对**，而且对错可以用手算验证。

官方原文与中文镜像：
[hierarchical_classification](https://docs.typesafe.ai/cookbooks/hierarchical_classification) ·
[中文版](https://datawhalechina.github.io/jev-cookbook/cookbooks/hierarchical_classification/)。"""),

md("""### 理论根基

- **每一步都是窄判断**：一道 `Choice` 的选项只有当前节点的子节点，描述短、彼此容易区分；
- **路径分**：一条路径上每条边都有一个概率，路径分是它们的几何平均
  `product(edge_probabilities) ** (1 / decisions)`。取几何平均，深的叶子不会仅仅因为多做几次判断而吃亏；
- **代码掌控制权**：走到哪里、保留几条、最后取哪一条，全在代码里。模型只在每一步回答“最属于哪个子节点”；
- **错误会往下传**：在高层选错，整棵子树都跟着错，所以贪心的风险集中在最上面几层。"""),

md("""### 1.1 定义分类树

路径写成 key 的列表，例如 `["digital", "phone", "flagship"]`；根的路径是空列表。"""),

code('''TREE = {
    "digital": {
        "_label": "数码电子",
        "phone": {"_label": "手机", "flagship": {"_label": "旗舰机"},
                  "midrange": {"_label": "中端机"}, "budget": {"_label": "入门机"}},
        "computer": {"_label": "电脑", "laptop": {"_label": "笔记本"},
                     "desktop": {"_label": "台式机"}, "tablet": {"_label": "平板"}},
        "audio": {"_label": "音频", "headphones": {"_label": "耳机"},
                  "speaker": {"_label": "音箱"}, "mic": {"_label": "麦克风"}},
        "wearable": {"_label": "智能穿戴", "smartwatch": {"_label": "智能手表"}, "band": {"_label": "手环"}},
    },
    "appliance": {
        "_label": "家电",
        "kitchen": {"_label": "厨电", "blender": {"_label": "搅拌机"}, "rice_cooker": {"_label": "电饭煲"}},
        "cleaning": {"_label": "清洁", "vacuum": {"_label": "吸尘器"}},
    },
    "fashion": {
        "_label": "服饰",
        "accessories": {"_label": "配饰", "watch": {"_label": "手表"}, "sunglasses": {"_label": "太阳镜"}},
        "bag": {"_label": "箱包"},
    },
}


def children_of(node):
    """[(key, 子树), …]，跳过以 _ 开头的说明性键。"""
    return [(key, child) for key, child in node.items() if not key.startswith("_") and isinstance(child, dict)]


def is_leaf(node):
    return not children_of(node)


def resolve(path):
    """沿路径走到节点。"""
    node = TREE
    for key in path:
        node = node[key]
    return node


def path_str(path):
    return "/".join(path)


def labels(path):
    """路径的中文写法，例如“数码电子 > 手机 > 旗舰机”。"""
    return " > ".join(label_of(resolve(path[:index + 1]), path[index]) for index in range(len(path)))


def label_of(node, key):
    return node.get("_label", key)


def print_tree(node, indent=0, key="ROOT"):
    print("  " * indent + ("🍃 " if is_leaf(node) else "📁 ") + f"{key}（{label_of(node, key)}）")
    for child_key, child in children_of(node):
        print_tree(child, indent + 1, child_key)


def count_leaves(node):
    kids = children_of(node)
    return 1 if not kids else sum(count_leaves(child) for _, child in kids)


print_tree(TREE)
print("\\n叶子数:", count_leaves(TREE))'''),

md("""### 1.2 定义待分类的商品

第三件是一只太阳能电波手表：带光伏表盘和电波校时，但它是传统手表，不是智能手表。
在这棵树里，它应当落在“服饰 > 配饰 > 手表”；“数码电子 > 智能穿戴 > 智能手表”是一个很容易被误选的叶子。"""),

code('''PRODUCTS = [
    "全新旗舰智能手机，6.7 寸 OLED，徕卡三摄，支持卫星通信，适合重度摄影用户。",
    "14 寸轻薄商务笔记本，锐龙 7，16GB 内存，续航约 18 小时，重量 1.2kg。",
    "太阳能电波手表，光伏表盘，六局电波校时，不锈钢表壳，可换皮质表带。",
]

for index, product in enumerate(PRODUCTS):
    print(f"[{index}] {product}")'''),

md("""### 1.3 本章离线示例数据

离线示例按（**商品的原文、路径**）对应，**只在没有密钥或密钥无效时才会被用到**。示例跟着商品走，
调整商品顺序之后，每件商品仍然用它自己的示例。
每一项是“站在这个节点上时，各个子节点的概率”，选项和这个节点的子节点一一对应，对不上时代码会报错。

示例只列了束宽为 2 时会经过的节点：把 `K` 改成 3，或者增加一件商品，都会碰到没有示例的节点，
`ts.call` 会指出缺的是哪一个，不会补一个均匀分布了事。"""),

code('''APPLIANCE_SAMPLE = {"kitchen": .70, "cleaning": .30}

# 三件商品的原文在这里各写一遍：键是（商品的原文、路径）。改了商品、新加一件商品，都取不到示例
PHONE = "全新旗舰智能手机，6.7 寸 OLED，徕卡三摄，支持卫星通信，适合重度摄影用户。"
LAPTOP = "14 寸轻薄商务笔记本，锐龙 7，16GB 内存，续航约 18 小时，重量 1.2kg。"
WATCH = "太阳能电波手表，光伏表盘，六局电波校时，不锈钢表壳，可换皮质表带。"

OFFLINE = {
    # 旗舰手机
    (PHONE, ""): {"digital": .95, "appliance": .03, "fashion": .02},
    (PHONE, "digital"): {"phone": .86, "computer": .06, "audio": .04, "wearable": .04},
    (PHONE, "appliance"): APPLIANCE_SAMPLE,
    (PHONE, "digital/phone"): {"flagship": .78, "midrange": .15, "budget": .07},
    (PHONE, "digital/computer"): {"laptop": .60, "desktop": .25, "tablet": .15},
    # 轻薄笔记本
    (LAPTOP, ""): {"digital": .93, "appliance": .04, "fashion": .03},
    (LAPTOP, "digital"): {"computer": .80, "phone": .10, "audio": .06, "wearable": .04},
    (LAPTOP, "appliance"): APPLIANCE_SAMPLE,
    (LAPTOP, "digital/computer"): {"laptop": .85, "desktop": .09, "tablet": .06},
    (LAPTOP, "digital/phone"): {"flagship": .60, "midrange": .25, "budget": .15},
    # 太阳能电波手表。第一层“数码电子”只比“服饰”高一点
    (WATCH, ""): {"digital": .55, "fashion": .40, "appliance": .05},
    (WATCH, "digital"): {"wearable": .40, "audio": .30, "phone": .18, "computer": .12},
    (WATCH, "fashion"): {"accessories": .95, "bag": .05},
    (WATCH, "digital/wearable"): {"smartwatch": .62, "band": .38},
    (WATCH, "fashion/accessories"): {"watch": .92, "sunglasses": .08},
}'''),

md("""### 1.4 在一个节点上提问

`ask_children()` 对一批路径各问一次“最属于哪个子节点”。几个问题相互独立，放在**同一次请求**里。
它返回每条路径上下一步各个子节点的概率，也就是路径上的“边概率”。"""),

code('''def choice_at(path):
    """对这条路径所在节点的直接子节点构造 Choice。"""
    node = resolve(path)
    return Choice(
        instructions=f"这件商品最属于这几个类别中的哪一个？现在在第 {len(path) + 1} 层，只依据产品的形态和用途。",
        criteria={key: label_of(child, key) for key, child in children_of(node)},
    )


def ask_children(text, paths):
    """paths：还没有到叶子的路径。返回 {路径字符串: {子节点 key: 概率}}。"""
    questions = {f"pick_{index}": choice_at(path) for index, path in enumerate(paths)}
    offline = {}
    for index, path in enumerate(paths):
        sample = OFFLINE.get((text, path_str(path)))
        if sample is not None:
            expected = {key for key, _ in children_of(resolve(path))}
            if set(sample) != expected:
                raise ValueError(f"示例分布的选项和「{labels(path) or '根'}」的子节点对不上："
                                 f"{sorted(sample)} ≠ {sorted(expected)}")
            offline[f"pick_{index}"] = fake_choice(sample)
    # 没有示例的路径不补默认值：ts.call 会把它的问题名列出来
    response = ts.call(text, questions, offline)
    return {path_str(path): dict(response.choices[f"pick_{index}"].probabilities)
            for index, path in enumerate(paths)}


shown = ask_children(PRODUCTS[2], [[], ["digital"]])
for path, distribution in shown.items():
    print(f"{labels(path.split('/')) if path else '根'}: {distribution}")'''),

md("""---

# 2. 贪心下行（Greedy Walk）

从根出发，每层问一次，沿着概率最高的那条边往下走，直到叶子。"""),

code('''def greedy(text):
    """每层选概率最高的子节点。返回 (路径, 各条边的概率)。"""
    path, edges = [], []
    while not is_leaf(resolve(path)):
        distribution = ask_children(text, [path])[path_str(path)]
        best = max(distribution, key=distribution.get)
        path, edges = path + [best], edges + [distribution[best]]
    return path, edges


def path_score(edges):
    """路径上各条边概率的几何平均。"""
    product = 1.0
    for probability in edges:
        product *= probability
    return product ** (1 / len(edges))


GREEDY = []
for index, product in enumerate(PRODUCTS):
    path, edges = greedy(product)
    GREEDY.append((path, edges))
    print(f"商品[{index}]")
    print(f"   {' × '.join(f'{probability:.2f}' for probability in edges)}  →  {labels(path)}")
    print(f"   路径分 {path_score(edges):.3f}\\n")'''),

md("""---

# 3. 束搜索（Beam，K=2）

每一层做三件事：

1. 把束里还没到叶子的路径各往下扩一步：每条路径的每个子节点都成为一条新路径，边概率取上一步给出的概率；
2. 已经到叶子的路径原样保留；
3. 按路径分排序，只留下最高的 K 条。

三件路径都到了叶子就停止。"""),

code('''def beam(text, width=2, trace=False):
    """返回按路径分从高到低排好的束，每项是 (路径, 各条边的概率)。"""
    paths = [([], [])]
    while not all(is_leaf(resolve(path)) for path, _ in paths):
        open_paths = [path for path, _ in paths if not is_leaf(resolve(path))]
        children = ask_children(text, open_paths)
        extended = [(path, edges) for path, edges in paths if is_leaf(resolve(path))]
        for path, edges in paths:
            for child, probability in children.get(path_str(path), {}).items():
                extended.append((path + [child], edges + [probability]))
        extended.sort(key=lambda item: path_score(item[1]), reverse=True)
        paths = extended[:width]
        if trace:
            print("   这一层的束：")
            for path, edges in paths:
                print(f"      {path_score(edges):.3f}  {labels(path)}")
    return paths


BEAM = []
for index, product in enumerate(PRODUCTS):
    print(f"商品[{index}]")
    paths = beam(product, trace=(index == 2))
    BEAM.append(paths)
    print(f"   最优路径 {labels(paths[0][0])}  路径分 {path_score(paths[0][1]):.3f}\\n")'''),

md("""### 3.1 两种方法放在一起比"""),

code('''print(f"{'商品':<6}{'贪心':<26}{'路径分':>7}{'束搜索':<26}{'路径分':>7}{'前两名之比':>12}")
for index, product in enumerate(PRODUCTS):
    greedy_path, greedy_edges = GREEDY[index]
    (best_path, best_edges), (_, second_edges) = BEAM[index]
    best, second = path_score(best_edges), path_score(second_edges)
    # 某个选项的概率恰好是 0 时，经过它的路径分就是 0；第二名的路径分是 0，比值没有定义
    ratio = f"{best / second:.2f}×" if second else "没有定义"
    same = "相同" if greedy_path == best_path else "不同"
    print(f"[{index}]  {labels(greedy_path):<24}{path_score(greedy_edges):>7.3f}  {labels(best_path):<24}"
          f"{best:>7.3f}  {ratio:>10}  {same}")'''),

md("""**观察要点**（离线示例的数值）

- **商品 0 和 1**：第一层就没有悬念（数码电子 0.95、0.93），两种方法走到同一个叶子：旗舰机、笔记本；
- **商品 2（太阳能电波手表）**：两种方法的结果不同。

  | 路径 | 三条边的概率 | 乘积 | 路径分（几何平均） |
  |---|---|---|---|
  | 数码电子 > 智能穿戴 > 智能手表（贪心） | 0.55 × 0.40 × 0.62 | 0.136 | 0.515 |
  | 服饰 > 配饰 > 手表（束搜索） | 0.40 × 0.95 × 0.92 | 0.350 | 0.704 |

  贪心在第一层选了数码电子（0.55 对 0.40），后面只能在这一支里找，最后落到智能手表。
  束搜索在第一层留下了“服饰”，它在第三层的路径分更高。两边的数字都可以用上面的乘法复核；
- **代价**：贪心每件商品问 3 个问题；束搜索（K=2）每件商品问 5 个（第一层 1 个，第二、三层各 2 个）；
- **前两名之比**接近 1 表示前两条路径几乎打平，结果不该被自动采纳。某个选项的概率恰好是 0 时，
  经过它的路径分就是 0，这时比值没有定义。
  真实运行时模型给出什么概率，以实际输出为准；离线示例只说明算法在这种概率下怎么走，不说明模型一定会这样给。"""),

md("""---

# 小结

| 方法 | 行为 | 代价 |
|---|---|---|
| 贪心下行 | 每层取最高概率的子节点，一条路走到叶子 | 每层 1 个问题 |
| 束搜索 K=2 | 每层保留路径分最高的两条，最后取最高的一条 | 每层最多 2 个问题 |

## 知识补充

- **官方的做法**：束宽 K=3，最大深度 12；同一条路径上的每一步是一次单独的请求，几条路径用线程并行，
  所以每一层是一轮请求。这里把同一层的几个问题放进同一次请求（它们相互独立），束宽取 2。
- **官方的数字**：在三个例子上（专利、商品、医学主题词各一个；2026-11-03，`jev-1.14.0`），
  束搜索三个叶子都选对，贪心选对两个——商品那一个例子里贪心选到了“宠物椅”，束搜索选到了“猫窗床”。
  官方没有报告 token 或费用。这些是官方的数字，不是本笔记的。
- **路径分只用来排序**：几何平均让不同深度的叶子可以比较。前两名的比值只作提示，官方也不用它来剪枝。
- **深树**：层数超过十层时，把乘法换成对数求平均，避免浮点数下溢。
- **进阶阅读**：什么时候该停下来交给人，见 [`../02_核心概念/04_置信度.ipynb`](../02_核心概念/04_置信度.ipynb)。"""),
]
