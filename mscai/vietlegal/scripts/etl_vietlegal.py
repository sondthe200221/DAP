import argparse
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from vietlegal.etl import run_etl

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--dataset-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, default=Path('data/processed'))
    args = parser.parse_args()
    run_etl(args.dataset_root, args.output)
