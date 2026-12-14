"""Extend the original bundled ontology once; curated code-tracing exercises."""
from engine import Knowledge, NS, BASE
from rdflib import Literal, BNode
from rdflib.namespace import RDF, OWL, XSD
from rdflib.collection import Collection
import contextlib, io
# Each tuple: concept prefix, level, code, expected output, alternative output.
# Alternative outputs are not asserted to diagnose a particular misconception.
items = [
('If',2,'x = 4\nif x > 2:\n    x += 3\nif x > 5:\n    print(x)','7','4'),
('If',3,'x = 3\nif x > 1:\n    x *= 2\nif x < 6:\n    x += 1\nif x == 6:\n    x -= 2\nprint(x)','4','7'),
('Else',2,'x = 5\nif x < 3:\n    x += 2\nelse:\n    x -= 2\nprint(x)','3','7'),
('Else',3,'x = 4\nif x % 2 == 0:\n    x += 1\nelse:\n    x -= 1\nif x > 5:\n    x *= 2\nelse:\n    x *= 3\nprint(x)','15','10'),
('Elif',1,'x = 0\nif x > 0:\n    print("positive")\nelif x == 0:\n    print("zero")\nelse:\n    print("negative")','zero','negative'),
('Elif',3,'x = 7\nif x > 10:\n    x = 0\nelif x > 5:\n    x -= 2\nelif x > 2:\n    x += 4\nelse:\n    x = 1\nprint(x)','5','9'),
('Comparison',2,'x = 5\ny = 5\nprint(x >= y)\nprint(x > y)','True\nFalse','True\nTrue'),
('Comparison',3,'x = 2\ny = 4\nz = 4\nprint(x < y <= z)\nprint(x < y < z)','True\nFalse','True\nTrue'),
('Equality',2,'a = 3\nb = 4\nb -= 1\nprint(a == b)\nprint(a != b)','True\nFalse','False\nTrue'),
('Equality',3,'x = 4\ny = 2\nif x != y:\n    y *= 2\nif x == y:\n    x += 1\nprint(x == y)','False','True'),
('And',1,'print(True and False)','False','True'),
('And',3,'x = 5\ny = 2\nif x > 3 and y < 4:\n    y += 3\nprint(x > 3 and y < 4)','False','True'),
('Or',1,'print(False or True)','True','False'),
('Or',3,'x = 2\ny = 6\nif x > 4 or y > 4:\n    y -= 4\nprint(x > 4 or y > 4)','False','True'),
('Not',1,'print(not False)','True','False'),
('Not',3,'x = 3\nif not (x < 2):\n    x -= 2\nprint(not (x == 1))','False','True'),
('ForLoop',2,'total = 0\nfor x in [2, 4, 6]:\n    total += x\nprint(total)','12','3'),
('ForLoop',3,'total = 0\nfor x in [3, 1, 4, 2]:\n    if x % 2 == 0:\n        total += x\n    else:\n        total -= x\nprint(total)','2','10'),
('Range',2,'total = 0\nfor i in range(4):\n    total += i\nprint(total)','6','10'),
('Range',3,'total = 0\nfor i in range(6):\n    if i % 2 == 0:\n        total += i\nprint(total)','6','12'),
('RangeBoundary',1,'for i in range(2, 4):\n    print(i)','2\n3','2\n3\n4'),
('RangeBoundary',3,'total = 0\nfor i in range(7, 1, -2):\n    total += i\nprint(total)','15','16'),
('While',1,'x = 0\nwhile x < 2:\n    print(x)\n    x += 1','0\n1','0\n1\n2'),
('While',3,'x = 1\ntotal = 0\nwhile x < 6:\n    total += x\n    x *= 2\nprint(total)','7','15'),
('WhileUpdate',1,'x = 0\nwhile x < 3:\n    x += 1\nprint(x)','3','1'),
('WhileUpdate',3,'x = 9\nsteps = 0\nwhile x > 2:\n    x -= 2\n    steps += 1\nprint(x)\nprint(steps)','1\n4','2\n3'),
('Break',1,'for x in [1, 2, 3]:\n    if x == 2:\n        break\n    print(x)','1','1\n2\n3'),
('Break',3,'total = 0\nfor i in range(2):\n    for j in range(4):\n        if j == 2:\n            break\n        total += 1\nprint(total)','4','2'),
('Continue',1,'for x in [1, 2, 3]:\n    if x == 2:\n        continue\n    print(x)','1\n3','1'),
('Continue',3,'total = 0\nfor i in range(6):\n    if i % 2 == 0:\n        continue\n    total += i\n    if total > 3:\n        break\nprint(total)','4','9'),
('NestedLoop',1,'for i in range(2):\n    for j in range(1):\n        print(i)','0\n1','0'),
('NestedLoop',2,'total = 0\nfor i in range(3):\n    for j in range(i):\n        total += 1\nprint(total)','3','9'),
('NestedIf',1,'x = 2\nif x > 0:\n    if x == 2:\n        print("yes")','yes','The code produces no output.'),
('NestedIf',2,'x = 3\nif x > 0:\n    if x % 2 == 0:\n        print("even")\n    else:\n        print("odd")\nelse:\n    print("negative")','odd','even'),
]
def extend(path=BASE/'PyMentorAI_Ontology.owl'):
    k=Knowledge(path);g=k.graph
    for prefix,level,code,expected,wrong in items:
        c=prefix+'Concept'; q=NS[f'Q_{c}_V2_L{level}'];assert c in k.concepts and not list(g.predicate_objects(q)),str(q)
        out=io.StringIO()
        with contextlib.redirect_stdout(out):exec(compile(code,str(q),'exec'),{'__builtins__':{'print':print,'range':range}})
        assert out.getvalue().rstrip('\n')==expected,(q,out.getvalue(),expected)
        def lit(p,v):g.add((q,p,Literal(v,datatype=XSD.string)))
        g.add((q,RDF.type,OWL.NamedIndividual));g.add((q,RDF.type,NS.CodeTracing));g.add((q,NS.assessesConcept,NS[c]));g.add((q,NS.hasDifficulty,NS[('Beginner','Intermediate','Advanced')[level-1]]))
        lit(NS.questionText,'What is the output of this Python code?');lit(NS.codeSnippet,code);lit(NS.correctAnswer,expected)
        opts=[]
        for suffix,value in [('correct',expected),('alternative',wrong),('other','The code raises an exception.')]:
            o=NS[f'Q_{c}_V2_L{level}_{suffix}'];opts.append(o);g.add((o,RDF.type,OWL.NamedIndividual));g.add((o,RDF.type,NS.AnswerOption));g.add((o,NS.optionText,Literal(value,datatype=XSD.string)));g.add((q,NS.hasOption,o))
        assert len({expected,wrong,'The code raises an exception.'})==3
        g.add((q,NS.hasCorrectOption,opts[0])); d=BNode();head=BNode();g.add((d,RDF.type,OWL.AllDifferent));g.add((d,OWL.distinctMembers,head));Collection(g,head,opts)
    g.serialize(destination=path,format='xml');k=Knowledge(path);print(len(k.questions),len(k.graph))
if __name__=='__main__':extend()
