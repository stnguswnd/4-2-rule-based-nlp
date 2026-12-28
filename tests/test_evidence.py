"""Read-only checks of published evidence, independent of the private checklist."""
import json
from pathlib import Path
import unittest

from evaluate import extraction_metrics
from src.sentiment import SentimentAnalyzer


ROOT = Path(__file__).resolve().parents[1]
REPORTS = ROOT / 'reports'


def analysis_rows():
    """Read the two failure tables without exporting any review text."""
    for line in (REPORTS / 'FAILURE_ANALYSIS.md').read_text(encoding='utf8').splitlines():
        if line.startswith('| '):
            yield [cell.strip() for cell in line.strip('|').split('|')]


class EvidenceTests(unittest.TestCase):
    def test_all_headwords_score_once(self):
        analyzer = SentimentAnalyzer()
        for term, entry in analyzer.lexicon.items():
            with self.subTest(term=term):
                result = analyzer.analyze(term)
                self.assertEqual([step['term'] for step in result['trace']], [term])
                self.assertEqual(result['score'], entry['score'])
                self.assertTrue(entry['reason'].strip())
        for name in ('extraction', 'sentiment'):
            report = json.loads((REPORTS / (name+'.json')).read_text(encoding='utf8'))
            self.assertEqual(analyzer.metadata, report['lexicon'])

    def test_challenge_matches_analysis(self):
        report = json.loads((REPORTS / 'extraction.json').read_text(encoding='utf8'))
        challenge = extraction_metrics(ROOT / 'tests/public/challenge_extraction.jsonl')
        self.assertEqual(challenge['metrics'], report['challenge_separate']['metrics'])
        rows = [row for row in analysis_rows() if row[0].startswith('challenge-')]
        self.assertGreaterEqual(len(rows), 5)
        self.assertCountEqual([row[0] for row in rows],
                              [item['id'] for item in challenge['failures']])
        for identifier, outcome, cause, risk in rows:
            self.assertIn('FN', outcome)
            self.assertTrue(cause and risk)
            item = next(f for f in challenge['failures'] if f['id'] == identifier)
            self.assertTrue(item['missing_types'])
            self.assertFalse(item['extra_types'])

    def test_sentiment_errors_and_documented_scores(self):
        report = json.loads((REPORTS / 'sentiment.json').read_text(encoding='utf8'))
        failures = {item['id']: item for item in report['failures']}
        analyzer = SentimentAnalyzer()
        for item in failures.values():
            result = analyzer.analyze(item['text'])
            self.assertEqual(result['trace'], item['trace'])
            self.assertEqual(result['score'], item['score'])
            self.assertEqual(result['label'], item['predicted_label'])
            self.assertNotEqual(result['label'], item['actual_label'])
        rows = [row for row in analysis_rows() if row[0].isdigit()]
        self.assertGreaterEqual(len(rows), 10)
        self.assertEqual(len(rows), len({row[0] for row in rows}))
        for identifier, outcome, cause, risk in rows:
            item = failures[identifier]
            labels, score = outcome.split(',')
            self.assertEqual(labels, f"{item['actual_label']}→{item['predicted_label']}")
            self.assertEqual(float(score), item['score'])
            self.assertTrue(cause and risk)
