"""Unit tests validating OPNsense MVC XML files, Menu structure, and 100% form <help> coverage."""

import pathlib
import unittest
import xml.etree.ElementTree as ET

_MVC_ROOT = pathlib.Path("src/opnsense/mvc")
_FORMS_DIR = _MVC_ROOT / "app/controllers/OPNsense/Aimr/forms"
_MENU_XML = _MVC_ROOT / "app/models/OPNsense/Aimr/Menu/Menu.xml"


class TestUIFormsAndMenu(unittest.TestCase):
    def test_all_mvc_xml_files_parse(self) -> None:
        xml_files = sorted(_MVC_ROOT.rglob("*.xml"))
        self.assertGreaterEqual(len(xml_files), 8)
        for path in xml_files:
            ET.parse(path)

    def test_every_form_field_has_non_empty_help(self) -> None:
        form_files = sorted(_FORMS_DIR.glob("*.xml"))
        self.assertEqual(
            [p.name for p in form_files],
            [
                "email.xml",
                "general.xml",
                "llm.xml",
                "prompts.xml",
                "schedules.xml",
                "sources.xml",
                "telegram.xml",
                "viber.xml",
                "whatsapp.xml",
            ],
        )
        missing: list[str] = []
        total_fields = 0
        for form_path in form_files:
            root = ET.parse(form_path).getroot()
            for field in root.findall("field"):
                total_fields += 1
                fid = (field.findtext("id") or "unknown").strip()
                help_text = (field.findtext("help") or "").strip()
                if not help_text:
                    missing.append(f"{form_path.name}:{fid}")
        self.assertGreater(total_fields, 50)
        self.assertEqual(missing, [], f"Fields missing <help>: {missing}")

    def test_menu_renamed_and_streamlined(self) -> None:
        root = ET.parse(_MENU_XML).getroot()
        aimr = root.find("./Services/Aimr")
        self.assertIsNotNone(aimr)
        self.assertEqual(aimr.attrib.get("VisibleName"), "AI Monitoring and Reporting")
        children = [child.tag for child in list(aimr)]
        self.assertEqual(children, ["Dashboard", "Reports", "Settings"])
        settings = aimr.find("Settings")
        self.assertEqual(settings.attrib.get("VisibleName"), "Configuration Settings")


if __name__ == "__main__":
    unittest.main()
