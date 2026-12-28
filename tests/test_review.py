"""Review provenance and amount boundaries, isolated from the real checklist."""
import hashlib
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from build_gold import build
from evaluate import apply_review, extraction_metrics
from src.extract import extract


class ReviewTests(unittest.TestCase):
    def setUp(self):
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.paths = [self.root / (part + '_extraction.jsonl') for part in ('gold', 'challenge')]
        for index, path in enumerate(self.paths):
            record = dict(id=str(index), text='test', entities=[], human_reviewed=True,
                          reviewed_by='fixture', reviewed_at='t')
            path.write_text(json.dumps(record), encoding='utf8')
        self.sheet = self.root / 'review.csv'
        self.sheet.write_text('id,status,reviewer,reviewed_at,notes\n'
                              '0,approved,fixture,t,\n1,approved,fixture,t,\n', encoding='utf8')

    def evaluate_pair(self):
        pair = [extraction_metrics(path) for path in self.paths]
        apply_review(*pair, self.paths, self.sheet)
        return pair

    def test_complete_evidence(self):
        for result in self.evaluate_pair():
            self.assertTrue(result['human_reviewed'])
            self.assertEqual(result['human_review_checklist_sha256'],
                             hashlib.sha256(self.sheet.read_bytes()).hexdigest())
            self.assertNotIn('fixture', json.dumps(result))

    def test_partial_or_stale(self):
        original = self.sheet.read_text(encoding='utf8')
        for field, replacement in [('approved', 'pending'), ('fixture', 'other'), (',t,', ',u,')]:
            self.sheet.write_text(original.replace(field, replacement, 1), encoding='utf8')
            self.assertFalse(any(r['human_reviewed'] for r in self.evaluate_pair()))
        self.sheet.unlink()
        self.assertFalse(any(r['human_reviewed'] for r in self.evaluate_pair()))

    def test_duplicate_id(self):
        self.sheet.write_text(self.sheet.read_text(encoding='utf8').replace('1,', '0,'), encoding='utf8')
        with self.assertRaises(ValueError):
            self.evaluate_pair()

    def test_repeated_sentence_cannot_inflate_coverage(self):
        path = self.paths[0]
        first = json.loads(path.read_text(encoding='utf8'))
        for change in ({'id':'new', 'text':' test '}, {'text':'different'}):
            pair = [first, {**first, **change}]
            path.write_text('\n'.join(map(json.dumps, pair)), encoding='utf8')
            with self.assertRaisesRegex(ValueError, 'unique'):
                extraction_metrics(path)

    def test_generator_checks_both_before_writing(self):
        self.paths[0].write_text('{}', encoding='utf8')
        before = [path.read_bytes() for path in self.paths]
        with self.assertRaises(FileExistsError):
            build(self.root)
        self.assertEqual(before, [path.read_bytes() for path in self.paths])

    def test_changed_during_evaluation(self):
        pair = [extraction_metrics(path) for path in self.paths]
        self.paths[1].write_bytes(self.paths[1].read_bytes() + b'\n')
        with self.assertRaises(ValueError):
            apply_review(*pair, self.paths, self.sheet)
        self.assertFalse(any(r['human_reviewed'] for r in pair))

    def test_amounts(self):
        text = '$1,234.50, $100. 123456789012345678901234567891원'
        rows = extract(text)
        self.assertEqual([r['normalized'] for r in rows], ['1234.5','100','123456789012345678901234567891'])
        self.assertEqual([r['raw'] for r in rows], [text[r['start']:r['end']] for r in rows])
        self.assertEqual(extract('$10,00, $100..'), [])
