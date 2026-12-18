"""Small deterministic checks for the graph rewrite, independent of EDA tools."""
import unittest
from copy import deepcopy
from fanout import BUF, LIMIT, buffer, check_contraction, loads


def sample(count):
    ports = {name: {'bits': [i]} for i, name in enumerate(['clk', 'reset_n', 'data'], 2)}
    cell = dict(type='sample_ff', port_directions=dict(D='input', CLK='input', RESET_B='input'),
                connections=dict(D=[4], CLK=[2], RESET_B=[3]))
    module = dict(ports=ports, netnames=deepcopy(ports),
                  cells={f'ff_{i}': deepcopy(cell) for i in range(count)})
    return {'modules': {BUF: {'ports': {'A': {'direction':'input'}, 'X': {'direction':'output'}}},
                        'study_top': module}}


class RewriteTests(unittest.TestCase):
    def test_boundary_sizes(self):
        for n in [7, 12, 35, 36, 37, 215, 216, 217, 257, 265]:
            with self.subTest(loads=n):
                design = sample(n)
                original = deepcopy(design['modules']['study_top'])
                report = buffer(design)
                result = design['modules']['study_top']
                self.assertEqual(report['previous_peak'], n)
                self.assertLessEqual(max(map(len, loads(result).values())), LIMIT)
                self.assertEqual(check_contraction(original, result), report['added'])
                for name in original['cells']:
                    self.assertEqual(result['cells'][name]['connections']['CLK'], [2])
                    self.assertEqual(result['cells'][name]['connections']['RESET_B'], [3])

    def test_detect_cycle(self):
        design = sample(7)
        original = deepcopy(design['modules']['study_top'])
        buffer(design)
        module = design['modules']['study_top']
        pins = next(c['connections'] for c in module['cells'].values() if c['type'] == BUF)
        pins['A'] = pins['X']
        with self.assertRaisesRegex(ValueError, 'illegal route'):
            check_contraction(original, module)

    def test_detect_pin_change(self):
        design = sample(7)
        original = deepcopy(design['modules']['study_top'])
        buffer(design)
        module = design['modules']['study_top']
        module['cells']['ff_0']['connections']['RESET_B'] = [2]
        with self.assertRaisesRegex(ValueError, 'buffer contraction mismatch'):
            check_contraction(original, module)


if __name__ == '__main__':
    unittest.main()
