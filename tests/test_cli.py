import unittest

from zephyron.cli import build_parser


class CliParserTests(unittest.TestCase):
    def test_gui_command_is_available(self):
        args = build_parser().parse_args(["gui"])
        self.assertEqual(args.command, "gui")

    def test_database_option_can_be_passed_to_gui(self):
        args = build_parser().parse_args(["--database", "custom.sqlite3", "gui"])
        self.assertEqual(args.command, "gui")
        self.assertEqual(str(args.database), "custom.sqlite3")

    def test_source_management_commands_are_available(self):
        sources = build_parser().parse_args(["sources"])
        remove = build_parser().parse_args(["remove", "old-notes.md"])
        self.assertEqual(sources.command, "sources")
        self.assertEqual(remove.command, "remove")
        self.assertEqual(str(remove.path), "old-notes.md")


if __name__ == "__main__":
    unittest.main()
