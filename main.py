"""Extract structured entities and explain rule-based sentiment for a supplied sentence."""
import argparse
import json
from src.extract import extract
from src.sentiment import SentimentAnalyzer


def main():
    """Print the caller's input-derived records and score traces without persistent contact logs."""
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--text',required=True)
    args=parser.parse_args()
    result={'entities':extract(args.text),'sentiment':SentimentAnalyzer().analyze(args.text)}
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':
    main()
