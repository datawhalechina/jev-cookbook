"""生成第一至三章的七本 Notebook（在线默认版 + offline/ 离线模拟版）；可从任意工作目录调用。"""
import argparse
import importlib

# 阅读顺序：第一章 → 第二章五册 → 第三章。执行器与测试都按这个顺序遍历。
CHAPTERS = [
    ("introduction", "认识 Jev"),
    ("system_one", "System One"),
    ("state", "状态"),
    ("primitives", "原语"),
    ("confidence", "置信度"),
    ("build_with_typesafe", "应用构建"),
    ("patterns", "架构模式"),
]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=["online", "offline", "both"], default="both")
    args = parser.parse_args(argv)
    variants = ["online", "offline"] if args.variant == "both" else [args.variant]
    for variant in variants:
        for slug, title in CHAPTERS:
            path = importlib.import_module(f"build_{slug}_notebook").build(variant=variant)
            print(f"[{variant}] {title}：{path}")


if __name__ == "__main__":
    main()
