import unittest
from pathlib import Path
from make_complete_figures import resolved_locations,tex


class FigureDeliveryTests(unittest.TestCase):
    def test_relative_clean_stage_paths_are_resolved_before_receipt(self):
        root,paper=resolved_locations('results/unified_v3','paper')
        self.assertTrue(root.is_absolute() and paper.is_absolute())
        self.assertEqual(root,Path('results/unified_v3').resolve())
        self.assertEqual(paper,Path('paper').resolve())
        # Every generated path can safely be relativized against the absolute
        # stage root even when the CLI arguments themselves were relative.
        relative=(paper/'figures/x.pdf').relative_to(Path.cwd())
        self.assertEqual(str(relative),'paper/figures/x.pdf')

    def test_long_table_fields_escape_and_allow_natural_breaks(self):
        value=tex('A_hops.all&x%')
        self.assertIn(r'\_\allowbreak{}',value)
        self.assertIn(r'.\allowbreak{}',value)
        self.assertIn(r'\&',value)
        self.assertIn(r'\%',value)


if __name__=='__main__':unittest.main()
