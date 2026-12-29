"""评测输入可以没有标题，普通文档和评测中的链接仍需检查。"""
import runpy
import tempfile
import unittest
from pathlib import Path


check_repo = runpy.run_path(str(Path(__file__).resolve().parents[1] / 'scripts/check-docs'))['check_repo']


class EvalDocsTest(unittest.TestCase):
    def test_only_case_data_can_omit_heading(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            skill = root / 'skills/demo'
            case = skill / 'evals/example'
            (case / 'files').mkdir(parents=True)
            (case / 'graders').mkdir()
            (skill / 'SKILL.md').write_text('---\nname: demo\ndescription: 示例\n---\n# demo\n## 用法\n')
            (case / 'case.yaml').write_text('name: example\n')
            (case / 'prompt.md').write_text('/demo\n')
            (case / 'graders/check.md').write_text('检查输出。\n')
            (case / 'files/brief.md').write_text('[材料](missing.md)\n')
            (case / 'README.md').write_text('说明\n')
            errors = check_repo(root)
            self.assertEqual(len(errors), 2, errors)
            self.assertTrue(any('README.md' in e and 'H1' in e for e in errors))
            self.assertTrue(any('missing.md' in e for e in errors))
