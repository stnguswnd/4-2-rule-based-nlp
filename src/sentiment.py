"""Transparent lexical scoring with local negation, intensification and bounded double-negation and predicate-denial forms."""
import re
from .lexicon import load_lexicon

# Clause delimiters: punctuation plus contrastive Korean conjunctions, preserving offsets.
CLAUSE = re.compile(r'[.!?;,\n]+|하지만|그러나|그런데|지만')
# Token boundaries retain Unicode words and every non-whitespace punctuation character.
TOKEN = re.compile(r'\w+|[^\w\s]',re.UNICODE)
# Long double-negation form first; the whole suffix is consumed once.
DOUBLE = re.compile(r'지\s*않(?:은|았던)\s*것(?:은|이)\s*아니(?:다|에요|었어요|었다)?')
# Copular denial reverses a predicate once: 재미없는 건 아니야 -> weak positive.
PREDICATE_DENIAL = re.compile(r'(?:는|은|던)\s*(?:건|것(?:은|이))\s*아니(?:야|다|에요|었어요|었다)?(?=$|[\s.!?;,])')
# Suffix supports present/past polite conjugations through stem matching.
NEG_AFTER = re.compile(r'지\s*(?:않|못|안)')
# Prefix tokens must stand alone and be directly adjacent through optional emphasis.
NEG_BEFORE = re.compile(r'(?:^|\s)(안|못)\s*(?:(?:매우|정말)\s*)?$')
# Only the nearest 매우/정말 before a term, optionally followed by 안/못.
EMPHASIS = re.compile(r'(?:^|\s)(매우|정말)\s*(?:(?:안|못)\s*)?$')


class SentimentAnalyzer:
    """Longest-expression-first matches with explainable span-local rule contributions."""
    def __init__(self,lexicon=None):
        """Compile vocabulary stems; restricted aliases supplement Korean inflections."""
        self.lexicon,self.metadata=load_lexicon() if lexicon is None else (lexicon,{})
        forms={}
        aliases={'나쁘다':['나쁜','나빴'],'기쁘다':['기쁜','기뻤'],'슬프다':['슬픈','슬펐'],
                 '재미있다':['재밌','재미있','재미있다'],'재미없다':['재미없'],
                 '아름답다':['아름다운','아름다웠'],'어렵다':['어려운','어려웠'],
                 '귀엽다':['귀여운','귀여웠'],'고맙다':['고마운','고마웠']}
        for term in self.lexicon:
            for form in [term[:-1] if term.endswith('다') else term,*aliases.get(term,[])]:
                # Identical stem aliases are deterministically resolved to the same headword.
                if form in forms and forms[form]!=term:
                    raise ValueError('colliding lemma forms')
                forms[form]=term
        self.forms=forms
        # Escape each literal alias and give the longest form precedence at the same offset.
        self.pattern=re.compile('|'.join(map(re.escape,sorted(forms,key=lambda value:(-len(value),value)))))

    def analyze(self,text,stage='double',emphasis_factor=1.5):
        """Return tokens/clauses and each base->negation->emphasis->final trace; zero maps negative."""
        stages={'lexicon':0,'negation':1,'emphasis':2,'double':3}
        if stage not in stages or emphasis_factor<=0:
            raise ValueError('unknown stage or nonpositive emphasis multiplier')
        if not isinstance(text,str):
            raise TypeError('text must be a string')
        level=stages[stage]
        boundaries=[(m.start(),m.end()) for m in CLAUSE.finditer(text)]
        clauses=[]
        start=0
        for left,right in boundaries+[(len(text),len(text))]:
            if left>start: clauses.append({'start':start,'end':left,'text':text[start:left]})
            start=right
        trace=[]
        for clause in clauses:
            cursor=clause['start']
            for match in self.pattern.finditer(text,clause['start'],clause['end']):
                if match.start()<cursor: continue
                lemma=self.forms[match.group()]
                base=self.lexicon[lemma]['score']
                prefix=text[max(clause['start'],match.start()-16):match.start()]
                suffix=text[match.end():clause['end']]
                sign,multiplier,end,rule=1,1.,match.end(),'lexicon'
                double=DOUBLE.match(suffix)
                if level>=3 and double:
                    multiplier=.5
                    end=match.end()+double.end()
                    rule='double_negation_attenuated'
                elif level>=3 and PREDICATE_DENIAL.match(suffix):
                    denial = PREDICATE_DENIAL.match(suffix)
                    sign, multiplier = -1, .5
                    end = match.end()+denial.end()
                    rule = 'predicate_denial_attenuated'
                elif level>=1 and (NEG_AFTER.match(suffix) or NEG_BEFORE.search(prefix)):
                    sign=-1
                    rule='negation'
                    after=NEG_AFTER.match(suffix)
                    if after: end=match.end()+after.end()
                emphasis=bool(level>=2 and EMPHASIS.search(prefix))
                if emphasis: multiplier*=emphasis_factor
                value=base*sign*multiplier
                trace.append({'term':lemma,'matched':match.group(),'start':match.start(),'end':end,
                              'clause_start':clause['start'],'clause_end':clause['end'],
                              'base_score':base,'negation_sign':sign,'multiplier':multiplier,
                              'rule':rule,'emphasis':emphasis,'final_score':value})
                cursor=end
        score=sum(item['final_score'] for item in trace)
        return {'stage':stage,'score':score,'label':int(score>0),'zero_policy':'negative',
                'zero_reason':('no_terms' if not trace else 'cancellation') if score==0 else None,
                'matched_terms':len(trace),'trace':trace,'clauses':clauses,
                'tokens':[{'text':m.group(),'start':m.start(),'end':m.end()} for m in TOKEN.finditer(text)]}
