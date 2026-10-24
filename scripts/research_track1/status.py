"""Read-only progress overview; does not start agents or execute experiments."""
import argparse
import json
from pathlib import Path


def main():
    root = Path(__file__).resolve().parents[2]
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workspace', type=Path, default=root)
    args = parser.parse_args()
    manifest = json.loads((root / 'docs/research-track1/manifest.json').read_text(encoding='utf-8'))
    print('Reference:', 'present' if (args.workspace / manifest['reference']).is_file() else 'MISSING: place research-track1.md in repository root')
    for track in manifest['tracks']:
        result = args.workspace / track['workspace'] / 'result.json'
        if not result.exists():
            state = 'OUTPUT_PRESENT' if result.parent.exists() and any(result.parent.iterdir()) else 'NOT_STARTED'
            print(f"{track['hypothesis']:3} {track['id']:14} {state}")
            continue
        try:
            doc = json.loads(result.read_text(encoding='utf-8'))
            if doc.get('track_id') != track['id'] or doc.get('format') != 'acre.research.track-result/1':
                raise ValueError('Track/result contract mismatch')
            print(f"{track['hypothesis']:3} {track['id']:14} {doc.get('execution_status', 'UNKNOWN'):12} {doc.get('verdict', 'UNKNOWN')}")
        except (OSError, ValueError) as error:
            print(f"{track['hypothesis']:3} {track['id']:14} INVALID_RESULT {type(error).__name__}")


if __name__ == '__main__':
    main()
