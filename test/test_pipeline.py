import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from unittest.mock import patch
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'python'))
from rb_workshop import Workshop, validate_export

class Pipeline(unittest.TestCase):
    def test_review_and_rejection(self):
        def judge(prompt,data,schema,**kwargs):
            self.assertEqual(data['standard'],'host art direction')
            return dict(identity=True,craft=False,style=True,behavior=True,
                        integration=True,score=92,observation='Bad seam')
        with TemporaryDirectory() as folder:
            studio=Workshop(generate=judge, scratch=folder,models=Path(folder)/'output',
                blender='unused',container='unused',bounds=[(-1,1)]*3,
                standard='host art direction',trial_rules='host measures motion')
            review=studio.inspect_image('request',None,[],None,[],'extension',skinned=True)
            self.assertFalse(review['matches'])
            self.assertEqual(review['failed'],['craft'])
            with patch('rb_workshop.sculpt.profile'),patch('rb_workshop.sculpt.design',return_value={'usable':False}):
                self.assertIsNone(studio.create_rig(Path(folder),'','','')[1])
            self.assertFalse(studio.models.exists())
            with self.assertRaises(ValueError): validate_export(b'invalid')
            with self.assertRaises(ValueError): studio.render([['invalid']])
