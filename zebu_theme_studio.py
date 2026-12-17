#!/usr/bin/env python3
"""ZEBU Theme Studio.

    python zebu_theme_studio.py            ouvre le Studio
    python zebu_theme_studio.py --sim …    (interne) fait tourner la fausse imprimante de l'aperçu
"""
import sys


def run():
    if len(sys.argv) > 1 and sys.argv[1] == "--sim":
        from studio import simrun
        simrun.main(sys.argv[2:])
        return
    from studio.main import main
    main()


if __name__ == "__main__":
    run()
