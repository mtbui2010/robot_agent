

























class SceneFilesTest(unittest.TestCase):
    def test_three_required_scene_files_exist(self):
        names = {p.stem for p in (Path(__file__).resolve().parents[1] / "sim" / "scenes").glob("*.xml")}
        self.assertTrue(REQUIRED_SCENES <= names, f"missing scenes: {REQUIRED_SCENES - names}")


