"""Run tracked source in an isolated directory, save it, then export the report."""
import argparse
from pathlib import Path

from flock.config import BASE_DIR
from flock.runner import execute


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir', type=Path, default=BASE_DIR / 'data')
    parser.add_argument('--output-root', type=Path, default=BASE_DIR / 'exports' / 'novi-runs')
    parser.add_argument('--commentary', choices=('on', 'off'), default=None)
    parser.add_argument('--kernel-name', default=None)
    parser.add_argument('--timeout', type=int, default=300)
    args = parser.parse_args()
    execute(input_dir=args.input_dir, output_root=args.output_root,
            commentary=None if args.commentary is None else args.commentary == 'on',
            kernel_name=args.kernel_name, timeout=args.timeout)


if __name__ == '__main__':
    main()
