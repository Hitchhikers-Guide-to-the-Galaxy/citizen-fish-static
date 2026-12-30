#!/usr/bin/env python3
"""Assemble the publishing artifact: copy the classic wiki folder unchanged,
then add the FedWiki client files and Vercel routing configuration."""
import argparse
import os
import shutil

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ignore(directory, names):
    return [n for n in names if n in ("owner.json", "__pycache__", ".DS_Store") or n.startswith(".git")]


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("out", nargs="?", default=os.path.join(ROOT, "site"))
    ap.add_argument("--wiki", default=os.path.join(ROOT, "wiki"))
    args = ap.parse_args()
    out = os.path.abspath(args.out)
    wiki = os.path.abspath(args.wiki)
    for protected in (ROOT, wiki, os.path.join(ROOT, "client")):
        if out == protected or protected.startswith(out + os.sep):
            raise SystemExit("Unsafe output directory: " + out)
    for protected in (wiki, os.path.join(ROOT, "client")):
        if out.startswith(protected + os.sep):
            raise SystemExit("Output directory is inside source: " + out)
    if os.path.exists(out):
        shutil.rmtree(out)
    shutil.copytree(wiki, out, ignore=ignore)
    shutil.copytree(os.path.join(ROOT, "client"), out, dirs_exist_ok=True, ignore=ignore)
    shutil.copy2(os.path.join(ROOT, "snippets", "fedwiki-flag.js"), os.path.join(out, "fedwiki-flag.js"))
    shutil.copy2(os.path.join(ROOT, "vercel.json"), os.path.join(out, "vercel.json"))
    os.makedirs(os.path.join(out, "system"), exist_ok=True)
    with open(os.path.join(out, "system", "factories.json"), "w") as f:
        f.write("[]\n")
    open(os.path.join(out, ".nojekyll"), "w").close()
    print("Publishing artifact -> " + out)


if __name__ == "__main__":
    main()
