



















































































class Lift(BodyTest):
    def test_a_height_in_metres_as_text(self):
        out = lift(None, inputs='-0.2')
        self.assertTrue(out['isdone'], out)
        self.assertEqual(self.sent(), {'lift_joint': -0.2})
        self.assertEqual(out['position'], -0.2)

    def test_the_named_heights(self):
        for name, expected in (('lowest', -0.5), ('highest', 0.0), ('home', 0.0)):
            lift(None, inputs=name)
            self.assertEqual(self.sent(), {'lift_joint': expected}, name)
