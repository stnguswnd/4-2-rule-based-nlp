"""Fixed fixtures are separate from both authored benchmark and NSMC held-out results."""
import unittest
from src.extract import extract,redact
from src.normalize import amount,phone,calendar_date
from src.lexicon import load_lexicon
from src.sentiment import SentimentAnalyzer
from evaluate import classification_metrics


class ExtractionTests(unittest.TestCase):
    """Test boundaries, independent normalization and invalid-input behavior."""
    def test_email_case(self):
        """Domain case folds; local part, plus and dots survive."""
        r=extract('연락 A.B+tag@SUB.EXAMPLE.COM으로요.')[0]
        self.assertEqual(r['normalized'],'A.B+tag@sub.example.com')
        self.assertEqual(r['raw'],'A.B+tag@SUB.EXAMPLE.COM')

    def test_phone_variants(self):
        """Seoul and three-digit prefixes reconstruct correctly."""
        for raw,want in [('021234567','02-123-4567'),('03112345678','031-1234-5678'),('01012345678','010-1234-5678')]:
            self.assertEqual(phone(raw)[0],want)

    def test_phone_long_rejected(self):
        """A valid-looking substring inside a longer digit string is never emitted."""
        self.assertEqual(extract('00101234567899999999'),[])
        self.assertEqual(extract('010-123-4567'),[])

    def test_leap(self):
        """Gregorian leap-year rules distinguish 2000, 1900 and 2023."""
        self.assertEqual(calendar_date('2000년 2월 29일')[0],'2000-02-29')
        self.assertEqual(extract('1900-02-29 2023년 2월 29일'),[])

    def test_inconsistent_date(self):
        """Mixed delimiters and impossible days are rejected as whole candidates."""
        self.assertEqual(extract('2024/01-15, 2024-04-31'),[])

    def test_korean_money(self):
        """Large units are summed rather than concatenating all digits."""
        self.assertEqual(amount('1억 2천만원'),('120000000','KRW'))
        self.assertEqual(amount('1만 2천원'),('12000','KRW'))

    def test_currency(self):
        """USD and KRW remain distinct; decimal normalization is exact."""
        self.assertEqual(amount('$1,234.50'),('1234.5','USD'))
        self.assertEqual(amount('10,000원'),('10000','KRW'))

    def test_bad_comma(self):
        """Malformed thousands separators do not produce shorter amount matches."""
        self.assertEqual(extract('10,00원 그리고 1,000,00원'),[])

    def test_usd_sentence_punctuation(self):
        """A dollar amount excludes one trailing sentence dot; malformed decimals remain rejected."""
        self.assertEqual(extract('비용 $100.')[0]['raw'],'$100')
        self.assertEqual(extract('비용 $100..'),[])

    def test_url_owns_nested(self):
        """Date/email/amount-looking URL content is not independently extracted."""
        text='https://EXAMPLE.COM/A?date=2024-01-15&email=a@example.com&price=$100'
        r=extract(text)
        self.assertEqual(len(r),1)
        self.assertEqual(r[0]['type'],'url')
        self.assertTrue(r[0]['normalized'].startswith('https://example.com/A?'))

    def test_url_parentheses(self):
        """Balanced path parentheses remain; unmatched enclosing punctuation is removed."""
        text='주소(https://example.com/Foo_(bar)).'
        r=extract(text)[0]
        self.assertEqual(r['raw'],'https://example.com/Foo_(bar)')
        self.assertEqual(text[r['start']:r['end']],r['raw'])

    def test_repeats(self):
        """Repeated equal entities retain independent original offsets."""
        r=extract('a@example.com 다시 a@example.com')
        self.assertEqual(len(r),2)
        self.assertNotEqual(r[0]['start'],r[1]['start'])

    def test_invalid_email(self):
        """Malformed dot sequence is rejected after candidate matching."""
        self.assertEqual(extract('a..b@example.com'),[])

    def test_input_type(self):
        """Nonstring input fails clearly; empty input yields no entities."""
        with self.assertRaises(TypeError):extract(None)
        self.assertEqual(extract(''),[])

    def test_redaction(self):
        """Contact text is removed before third-party review logging."""
        r=redact('a@example.com 010-1234-5678 https://example.com')
        self.assertNotIn('example.com',r)
        self.assertNotIn('1234',r)


class SentimentTests(unittest.TestCase):
    """Test explicit scoring stages and local scope with non-evaluation fixtures."""
    @classmethod
    def setUpClass(cls):
        """Load the same fixed pre-evaluation vocabulary once."""
        cls.analyzer=SentimentAnalyzer()

    def test_lexicon_sizes(self):
        """Count distinct base entries and genuinely new domain words."""
        _,metadata=load_lexicon()
        self.assertGreaterEqual(metadata['base_unique'],200)
        self.assertGreaterEqual(metadata['domain_new'],30)
        self.assertEqual(metadata['conflicts'],0)

    def test_negation_emphasis(self):
        """맛있다 +2 times past negation -1 and emphasis 1.5 equals -3."""
        r=self.analyzer.analyze('정말 맛있지 않았어요')
        self.assertEqual(r['score'],-3)
        self.assertEqual(r['trace'][0]['base_score'],2)
        self.assertEqual(r['trace'][0]['multiplier'],1.5)

    def test_prefix_negation(self):
        """안/못 prefix tokens reverse only the adjacent expression."""
        self.assertEqual(self.analyzer.analyze('안 좋다')['score'],-2)
        self.assertEqual(self.analyzer.analyze('정말 안 좋다')['score'],-3)

    def test_clause_boundary(self):
        """Negation does not leak across a sentence or contrast clause."""
        r=self.analyzer.analyze('안 좋다. 맛있다')
        self.assertEqual([t['final_score'] for t in r['trace']],[-2,2])
        self.assertEqual(len(r['clauses']),2)

    def test_double_negation(self):
        """The supported long expression is consumed once and yields attenuated positive."""
        r=self.analyzer.analyze('좋지 않은 것은 아니다')
        self.assertEqual(r['score'],1)
        self.assertEqual(r['matched_terms'],1)
        self.assertEqual(r['trace'][0]['rule'],'double_negation_attenuated')

    def test_ablation_mutation(self):
        """Deliberately disabling suffix negation flips the expected sign in isolation."""
        self.assertEqual(self.analyzer.analyze('좋지 않다','lexicon')['score'],2)
        self.assertEqual(self.analyzer.analyze('좋지 않다','negation')['score'],-2)

    def test_longest_domain(self):
        """Long domain phrases prevent constituent terms from being scored twice."""
        r=self.analyzer.analyze('응대불량')
        self.assertEqual(r['matched_terms'],1)
        self.assertEqual(r['trace'][0]['term'],'응대불량')

    def test_zero_reasons(self):
        """Unregistered terms and exact cancellation are distinguishable despite label 0."""
        self.assertEqual(self.analyzer.analyze('책상')['zero_reason'],'no_terms')
        self.assertEqual(self.analyzer.analyze('좋다 싫다')['zero_reason'],'cancellation')
        self.assertEqual(self.analyzer.analyze('책상')['label'],0)

    def test_preserved_offsets(self):
        """Tokens/clauses retain slices of the unmodified Unicode input."""
        text='정말 좋아요! 배송빠름'
        r=self.analyzer.analyze(text)
        for t in r['tokens']+r['clauses']:
            self.assertEqual(text[t['start']:t['end']],t['text'])

    def test_metrics_independent(self):
        """Known confusion [[1,1],[0,2]] gives accuracy .75 and macro F1 11/15."""
        r=classification_metrics([0,0,1,1],[0,1,1,1])
        self.assertEqual(r['accuracy'],.75)
        self.assertAlmostEqual(r['macro_f1'],11/15)

    def test_bad_stage(self):
        """Unknown stage or nonpositive multiplier is rejected."""
        with self.assertRaises(ValueError):self.analyzer.analyze('좋다','unknown')
        with self.assertRaises(ValueError):self.analyzer.analyze('좋다',emphasis_factor=0)




class PredicateDenialTests(unittest.TestCase):
    def test_negative_predicate_denied_is_weak_positive(self):
        result = SentimentAnalyzer().analyze('영화가 재미없는 건 아니야')
        self.assertEqual(result['score'], 1)
        self.assertEqual(result['label'], 1)
        self.assertEqual(result['trace'][0]['rule'], 'predicate_denial_attenuated')

    def test_positive_predicate_denied_is_weak_negative(self):
        result = SentimentAnalyzer().analyze('영화가 재미있는 건 아니야')
        self.assertEqual(result['score'], -1)
        self.assertEqual(result['label'], 0)

    def test_denial_stage_and_clause_are_bounded(self):
        analyzer = SentimentAnalyzer()
        self.assertEqual(analyzer.analyze('재미없는 건 아니야', stage='emphasis')['score'], -2)
        self.assertEqual(analyzer.analyze('재미없다. 그건 아니야')['score'], -2)
        self.assertEqual(analyzer.analyze('재미없는 건 아니야말로')['score'], -2)

    def test_existing_double_negation_unchanged(self):
        self.assertEqual(SentimentAnalyzer().analyze('좋지 않은 것은 아니다')['score'], 1)


if __name__=='__main__':
    unittest.main()
