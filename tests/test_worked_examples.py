"""Independent arithmetic for the editorial examples. These are regression tests only."""
import math
import unittest
from collections import Counter

from evals.teachers.worked import items, EXAMPLES


def choice(key):
    item=EXAMPLES[key]
    return item["choices"][item["answer"]]


class WorkedExamples(unittest.TestCase):
    def test_every_video_has_one_in_scope_pair(self):
        checked=items()
        self.assertEqual(12,len({l["video_id"] for l,c,e in checked}))
        self.assertEqual(Counter({0:4,1:4,2:4}),Counter(e["answer"] for l,c,e in checked))
        for lesson,ch,item in checked:
            self.assertIn(item["quote"],ch["text"])
            self.assertTrue(all(lesson["chapters"][item["topic"]].get(s) for s in ("text","visual")))

    def test_laplace_inverse_shift_and_delay(self):
        self.assertEqual(choice("gp-01"),"2f(t) − g(t)")
        self.assertEqual(choice("gp-02"),"(s+2)/((s+2)² + 1)")
        self.assertEqual(choice("gp-03"),"e^(−2s)")
        # Numeric integrals for a decaying cosine and a delayed unit signal.
        for s in (1.25,2.5,4):
            h=.0001
            y=h*sum(math.exp(-(2+s)*((j+.5)*h))*math.cos((j+.5)*h) for j in range(100000))
            self.assertAlmostEqual(y,(s+2)/((s+2)**2+1),7)
            delayed=math.exp(-s*2)/s
            self.assertAlmostEqual(math.exp(-2*s),delayed/(1/s))
            self.assertNotAlmostEqual(math.exp(-2),delayed/(1/s))

    def test_integral_sign_and_squared_denominator(self):
        self.assertEqual(choice("gp-04"),"(9 − 4) / (9 + 4)²")
        h=.0001
        integral=sum(t*math.cos(2*t)*math.exp(-3*t)*h for t in ((j+.5)*h for j in range(140000)))
        self.assertAlmostEqual(integral,5/169,8)
        self.assertNotAlmostEqual(integral,5/13)
        self.assertNotAlmostEqual(integral,-5/169)

    def test_no_finite_upper_limit_and_convolution(self):
        self.assertIn("without bound",choice("gp-05"))
        def val(r):
            return .5*math.log((r*r+1)/2)
        # Each new decade adds a positive amount bounded away from zero.
        for power in range(10):
            self.assertGreater(val(10**(power+1))-val(10**power),1.9)
        self.assertEqual(choice("gp-06"),"(3 − √3)/5")
        t=math.pi/6
        h=t/5000
        result=sum(math.cos(2*u)*math.cos(3*(t-u))*h for u in ((j+.5)*h for j in range(5000)))
        self.assertAlmostEqual(result,(3-math.sqrt(3))/5,8)
        for distractor in (0,-.6,.6):
            self.assertNotAlmostEqual(result,distractor)

    def test_vectors_linearity_and_composition(self):
        self.assertIn("−3, 2",choice("threeblue-01"))
        self.assertEqual(choice("threeblue-02"),"3i − 4j")
        self.assertEqual((3,-2*2),(3,-4))
        self.assertIn("origin",choice("threeblue-03"))
        def slide(x,y):return x+1,y
        self.assertNotEqual((0,0),slide(0,0))
        self.assertTrue(choice("threeblue-04").startswith("Use RS"))
        def shear(x,y):return x+y,y
        def rotate(x,y):return -y,x
        self.assertEqual((0,3),rotate(*shear(3,0)))
        self.assertEqual((3,3),shear(*rotate(3,0)))

    def test_basis_columns_and_area(self):
        self.assertIn("first column",choice("threeblue-05"))
        a,b=((1,0,0),(0,1,0),(0,0,1)),((2,0,0),(3,1,0),(4,0,1))
        self.assertEqual({(0,0),(1,0),(2,0)},{(i,j) for i in range(3) for j in range(3) if a[i][j]!=b[i][j]})
        self.assertIn("6 to 4",choice("threeblue-06"))
        # Check the polygon that the graphic draws with the shoelace formula.
        for vertices,expected in [([(0,0),(3,0),(3,2),(0,2)],6), ([(0,0),(3,2),(4,4),(1,2)],4)]:
            area=sum(a*d-b*c for (a,b),(c,d) in zip(vertices,vertices[1:]+vertices[:1]))/2
            self.assertEqual(area,expected)
