"""Contract tests for the restricted YAML reader."""

from pathlib import Path
import sys
import unittest


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "tools"))

import yamlmin  # noqa: E402  (the module under test is imported by path)


class YamlSubsetTests(unittest.TestCase):
    def test_reads_mappings_and_scalars(self):
        data = yamlmin.loads(
            """
            # a comment
            id: nx30pro
            display_name: H3C Magic NX30 Pro   # trailing comment
            kernel: "6.6"
            quoted: 'value: with colon'
            enabled: true
            disabled: false
            empty:
            number: 42
            """
        )
        self.assertEqual("nx30pro", data["id"])
        self.assertEqual("H3C Magic NX30 Pro", data["display_name"])
        self.assertEqual("6.6", data["kernel"])
        self.assertEqual("value: with colon", data["quoted"])
        self.assertIs(True, data["enabled"])
        self.assertIs(False, data["disabled"])
        self.assertIsNone(data["empty"])
        self.assertEqual(42, data["number"])

    def test_reads_nested_mappings(self):
        data = yamlmin.loads(
            """
            source:
              repository: https://github.com/immortalwrt/immortalwrt.git
              revision: 2e13223aaa378a2cfcd01b9739aef6fa3cc645e1
            """
        )
        self.assertEqual(
            "https://github.com/immortalwrt/immortalwrt.git", data["source"]["repository"]
        )
        self.assertEqual(
            "2e13223aaa378a2cfcd01b9739aef6fa3cc645e1", data["source"]["revision"]
        )

    def test_reads_block_sequences_of_scalars(self):
        data = yamlmin.loads(
            """
            partitions:
              - BL2
              - FIP
            """
        )
        self.assertEqual(["BL2", "FIP"], data["partitions"])

    def test_reads_sequences_at_the_parent_indentation(self):
        data = yamlmin.loads(
            """
            partitions:
            - BL2
            - FIP
            """
        )
        self.assertEqual(["BL2", "FIP"], data["partitions"])

    def test_reads_sequences_of_mappings(self):
        data = yamlmin.loads(
            """
            feeds:
              - id: packages
                repository: https://github.com/immortalwrt/packages.git
                revision: e6b6f0a1f46e72d2c4973dac3909dca63f347a94
              - id: luci
                repository: https://github.com/immortalwrt/luci.git
                revision: cc142cd196d425d9f14f9c18f072913730b642ce
            """
        )
        self.assertEqual(2, len(data["feeds"]))
        self.assertEqual("packages", data["feeds"][0]["id"])
        self.assertEqual("luci", data["feeds"][1]["id"])
        self.assertEqual(
            "cc142cd196d425d9f14f9c18f072913730b642ce", data["feeds"][1]["revision"]
        )

    def test_reads_nested_blocks_inside_a_sequence_entry(self):
        data = yamlmin.loads(
            """
            variants:
              - id: full
                package_set: full
                layers:
                  - a.config
                  - b.config
            """
        )
        self.assertEqual(["a.config", "b.config"], data["variants"][0]["layers"])

    def test_reads_flow_sequences_of_scalars(self):
        data = yamlmin.loads("values: [a, b, 3]\n")
        self.assertEqual(["a", "b", 3], data["values"])

    def test_keeps_hash_inside_a_quoted_scalar(self):
        data = yamlmin.loads("value: 'a # b'\n")
        self.assertEqual("a # b", data["value"])

    def test_rejects_duplicate_keys(self):
        with self.assertRaises(yamlmin.YamlError) as error:
            yamlmin.loads("id: a\nid: b\n")
        self.assertIn("duplicate key", str(error.exception))

    def test_rejects_tabs(self):
        with self.assertRaises(yamlmin.YamlError) as error:
            yamlmin.loads("id:\n\tvalue: a\n")
        self.assertIn("tab indentation", str(error.exception))

    def test_rejects_anchors_and_aliases(self):
        with self.assertRaises(yamlmin.YamlError):
            yamlmin.loads("id: &anchor value\n")
        with self.assertRaises(yamlmin.YamlError):
            yamlmin.loads("id: *alias\n")

    def test_rejects_tags_and_block_scalars(self):
        with self.assertRaises(yamlmin.YamlError):
            yamlmin.loads("id: !!str value\n")
        with self.assertRaises(yamlmin.YamlError):
            yamlmin.loads("id: |\n  text\n")

    def test_rejects_flow_mappings(self):
        with self.assertRaises(yamlmin.YamlError):
            yamlmin.loads("id: {a: b}\n")

    def test_rejects_multiple_documents(self):
        with self.assertRaises(yamlmin.YamlError):
            yamlmin.loads("---\nid: a\n")

    def test_reports_the_line_of_a_failure(self):
        with self.assertRaises(yamlmin.YamlError) as error:
            yamlmin.loads("id: a\nbroken\n", name="sample.yml")
        self.assertIn("sample.yml:2", str(error.exception))

    def test_empty_document_is_an_empty_mapping(self):
        self.assertEqual({}, yamlmin.loads("\n# only a comment\n"))


if __name__ == "__main__":
    unittest.main()
