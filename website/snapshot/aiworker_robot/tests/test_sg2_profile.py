




































































    def test_limits_are_the_urdf_limits_and_sourced(self):
        limits = urdf_limits()
        for name in JOINTS:
            joint = self.joints[name]
            self.assertEqual((joint['lower']['value'], joint['upper']['value']), limits[name][:2], name)
            self.assertEqual((joint['lower']['source'], joint['upper']['source']), ('sourced', 'sourced'), name)
            self.assertIn('ffw_sg2_follower.urdf', joint['lower']['ref'], name)
