import contextlib
import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts.check_local_doc_refs import find_missing_references, main


class CheckLocalDocRefsTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.root = Path(self.temp_dir.name)

    def write(self, relative_path: str, content: str) -> Path:
        path = self.root / relative_path
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def test_valid_include_reference(self) -> None:
        self.write("partials/common.adoc", "共通内容\n")
        self.write("index.adoc", "include::partials/common.adoc[]\n")

        self.assertEqual(find_missing_references(self.root), [])

    def test_valid_image_reference(self) -> None:
        self.write("images/logo.png", "image")
        self.write("index.adoc", "image::images/logo.png[ロゴ]\n")

        self.assertEqual(find_missing_references(self.root), [])

    def test_missing_include_reference(self) -> None:
        source = self.write("guide.adoc", "include::missing.adoc[]\n")

        self.assertEqual(
            find_missing_references(self.root),
            [(source, "missing.adoc")],
        )

    def test_missing_image_reference(self) -> None:
        source = self.write("guide.adoc", "image::missing.png[画像]\n")

        self.assertEqual(
            find_missing_references(self.root),
            [(source, "missing.png")],
        )

    def test_http_and_https_references_are_skipped(self) -> None:
        self.write(
            "guide.adoc",
            "include::http://example.test/remote.adoc[]\n"
            "image::https://example.test/image.png[画像]\n",
        )

        self.assertEqual(find_missing_references(self.root), [])

    def test_dynamic_attribute_references_are_skipped(self) -> None:
        self.write(
            "guide.adoc",
            "include::{partialsdir}/common.adoc[]\n"
            "image::images/{logo}.png[ロゴ]\n",
        )

        self.assertEqual(find_missing_references(self.root), [])

    def test_references_in_comments_and_literal_blocks_are_skipped(self) -> None:
        source = self.write(
            "guide.adoc",
            "// include::line-comment.adoc[]\n"
            "////\n"
            "include::block-comment.adoc[]\n"
            "image::block-comment.png[画像]\n"
            "////\n"
            "----\n"
            "include::listing-block.adoc[]\n"
            "image::listing-block.png[画像]\n"
            "----\n"
            "....\n"
            "include::literal-block.adoc[]\n"
            "image::literal-block.png[画像]\n"
            "....\n"
            "include::missing.adoc[]\n"
            "image::missing.png[画像]\n",
        )

        self.assertEqual(
            find_missing_references(self.root),
            [(source, "missing.adoc"), (source, "missing.png")],
        )

    def test_nested_relative_references(self) -> None:
        self.write("includes/common.adoc", "共通内容\n")
        self.write("images/logo.png", "image")
        self.write(
            "guide/nested/index.adoc",
            "include::../../includes/common.adoc[]\n"
            "image::../../images/logo.png[ロゴ]\n",
        )

        self.assertEqual(find_missing_references(self.root), [])

    def test_adoc_named_directory_is_not_read_as_a_file(self) -> None:
        (self.root / "directory.adoc").mkdir()
        self.write("guide.adoc", "通常の本文\n")

        self.assertEqual(find_missing_references(self.root), [])

    def test_no_adoc_files(self) -> None:
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout):
            result = main([str(self.root)])

        self.assertEqual(result, 0)
        self.assertIn("No .adoc files found", stdout.getvalue())

    def test_nonexistent_directory_returns_two_and_prints_error(self) -> None:
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr):
            result = main([str(self.root / "missing")])

        self.assertEqual(result, 2)
        self.assertIn("Not a directory", stderr.getvalue())

    def test_read_error_returns_two_and_prints_error(self) -> None:
        self.write("guide.adoc", "通常の本文\n")
        stderr = io.StringIO()

        with patch(
            "scripts.check_local_doc_refs.Path.read_text",
            side_effect=OSError("permission denied"),
        ):
            with contextlib.redirect_stderr(stderr):
                result = main([str(self.root)])

        self.assertEqual(result, 2)
        self.assertIn("Unable to inspect documentation", stderr.getvalue())
        self.assertIn("permission denied", stderr.getvalue())

    def test_invalid_encoding_returns_two_and_prints_error(self) -> None:
        source = self.root / "guide.adoc"
        source.write_bytes(b"\xff")
        stderr = io.StringIO()

        with contextlib.redirect_stderr(stderr):
            result = main([str(self.root)])

        self.assertEqual(result, 2)
        self.assertIn("Unable to inspect documentation", stderr.getvalue())
        self.assertIn("invalid start byte", stderr.getvalue())

    def test_missing_reference_is_printed_and_returns_one(self) -> None:
        source = self.write("guide.adoc", "include::missing.adoc[]\n")
        stdout = io.StringIO()

        with contextlib.redirect_stdout(stdout):
            result = main([str(self.root)])

        self.assertEqual(result, 1)
        self.assertIn(str(source), stdout.getvalue())
        self.assertIn("missing.adoc", stdout.getvalue())


if __name__ == "__main__":
    unittest.main()
