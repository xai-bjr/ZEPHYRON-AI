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

    def test_rebuild_and_history_commands_are_available(self):
        rebuild = build_parser().parse_args(["rebuild", "./documents"])
        history = build_parser().parse_args(["history", "--clear"])
        self.assertEqual(rebuild.command, "rebuild")
        self.assertEqual(str(rebuild.path), "documents")
        self.assertEqual(history.command, "history")
        self.assertTrue(history.clear)

    def test_search_accepts_source_filter(self):
        search = build_parser().parse_args(["search", "network", "--source", "./docs"])
        self.assertEqual(search.command, "search")
        self.assertEqual(search.source.name, "docs")


if __name__ == "__main__":
    unittest.main()
