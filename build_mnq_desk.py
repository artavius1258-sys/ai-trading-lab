"""Bundle the local paper dashboard into a standalone HTML file."""
import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", nargs="?", default="mnq-command-center.html")
    args = parser.parse_args()
    root = Path(__file__).resolve().parent / "dashboard"
    html = (root / "index.html").read_text(encoding="utf-8")
    css = (root / "style.css").read_text(encoding="utf-8")
    html = html.replace('<link rel="stylesheet" href="style.css">', "<style>\n" + css + "\n</style>")
    scripts = []
    for name in ("engine.js", "research.js", "app.js"):
        html = html.replace(f'<script defer src="{name}"></script>', "")
        source = (root / name).read_text(encoding="utf-8").replace("</script", "<\\/script")
        scripts.append("<script>\n" + source + "\n</script>")
    html = html.replace("</body>", "\n".join(scripts) + "\n</body>")
    Path(args.output).write_text(html, encoding="utf-8")
    print(f"Created {args.output}")


if __name__ == "__main__":
    main()
