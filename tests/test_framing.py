import math
import unittest
from framing import inside, required_fov

class FramingTests(unittest.TestCase):
    def test_center_pass_can_hide_cropped_eye(self):
        self.assertTrue(inside((.5,.5,3)))
        self.assertFalse(inside((-.02,.7,3)))
        self.assertGreater(required_fov([(-.02,.7,3),(.5,.5,3)],45),45)

    def test_fit_is_constant_for_endpoints(self):
        points=[(.2,.6,3),(.85,.75,3),(1.10,.5,3)]
        fov=required_fov(points,42)
        ratio=math.tan(math.radians(fov/2))/math.tan(math.radians(21))
        self.assertTrue(all(inside((.5+(x-.5)/ratio,.5+(y-.5)/ratio,z),.0549,.0549) for x,y,z in points))

    def test_behind_camera_cannot_be_fixed_by_fov(self):
        self.assertIsNone(required_fov([(.5,.5,-1)],45))

    def test_geometry_failure_cannot_be_overruled(self):
        from checks import manifest_geometry_status
        self.assertEqual(manifest_geometry_status({'issues':[{'code':'framing_eyes'}]}),('fail',True))
        self.assertEqual(manifest_geometry_status({'issues':[{'code':'hand_contact_error'}]}),('fail',False))
        self.assertEqual(manifest_geometry_status(None),('uncertain',False))
        self.assertEqual(manifest_geometry_status({'issues':[]}),('pass',False))

    def test_no_unnecessary_widening(self):
        self.assertEqual(required_fov([(.4,.6,2)],45),45)
