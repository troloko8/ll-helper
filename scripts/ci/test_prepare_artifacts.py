import tempfile
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

from prepare_artifacts import prepare, redact


class ArtifactTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.stage = self.root / 'staging'

    def xml(self, path='ci-vitest.xml'):
        target = self.root / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text('''<testsuite tests="2" failures="1" errors="0" skipped="0" time="0.25">
          <properties><property name="password" value="private"/></properties>
          <testcase name="handles token=value" time="0.1"/>
          <testcase name="fails" classname="Example" time="0.15">
            <failure message="expected 1 but got 2; token=private">expected 1 but got 2
at Example.test(Example.java:12)
Bearer private</failure>
            <system-out>private console</system-out><system-err>private stderr</system-err>
          </testcase></testsuite>''')
        return target

    def test_failed_frontend_preserves_evidence_and_original(self):
        source = self.xml()
        original = source.read_bytes()
        available, errors = prepare('frontend', self.root, self.stage,
                                    {'TEST_OUTCOME': 'failure', 'BUILD_OUTCOME': 'skipped'})
        self.assertTrue(available)
        self.assertEqual(errors, [])
        self.assertEqual(source.read_bytes(), original)
        cleaned = (self.stage / source.name).read_text()
        self.assertNotIn('private', cleaned)
        self.assertNotIn('system-out', cleaned)
        self.assertNotIn('system-err', cleaned)
        self.assertNotIn('properties', cleaned)
        self.assertIn('at Example.test(Example.java:12)', cleaned)
        root = ET.fromstring(cleaned)
        self.assertEqual(root.attrib['tests'], '2')
        self.assertEqual(root.attrib['time'], '0.25')
        self.assertEqual(root.find('testcase').get('name'), 'handles token=value')

    def test_success_frontend_includes_metrics(self):
        self.xml()
        (self.root / 'ci-bundle-metrics.json').write_text('{"bytes":123}')
        available, errors = prepare('frontend', self.root, self.stage,
                                    {'TEST_OUTCOME': 'success', 'BUILD_OUTCOME': 'success'})
        self.assertTrue(available)
        self.assertEqual(errors, [])
        self.assertEqual(len(list(self.stage.iterdir())), 2)

    def test_missing_success_report_fails_but_failure_is_unavailable(self):
        for outcome, expected_errors in [('success', 1), ('failure', 0), ('skipped', 0)]:
            with self.subTest(outcome=outcome):
                available, errors = prepare('backend', self.root, self.stage, {'VERIFY_OUTCOME': outcome})
                self.assertFalse(available)
                self.assertEqual(len(errors), expected_errors)

    def test_corrupt_report_does_not_discard_valid_backend_report(self):
        self.xml('target/surefire-reports/TEST-valid.xml')
        (self.root / 'target/surefire-reports/TEST-invalid.xml').write_text('<broken')
        available, errors = prepare('backend', self.root, self.stage, {'VERIFY_OUTCOME': 'failure'})
        self.assertTrue(available)
        self.assertEqual(errors, ['TEST-invalid.xml'])
        self.assertEqual([p.name for p in self.stage.iterdir()], ['TEST-valid.xml'])

    def test_skipped_step_ignores_old_reports_and_clears_staging(self):
        self.xml()
        self.stage.mkdir()
        (self.stage / 'old.xml').write_text('old')
        available, errors = prepare('frontend', self.root, self.stage, {'TEST_OUTCOME': 'skipped'})
        self.assertFalse(available)
        self.assertEqual(errors, [])

    def test_invalid_json_and_xml_entities_are_not_published(self):
        (self.root / 'ci-vitest.xml').write_text('<!DOCTYPE x [<!ENTITY x "value">]><testsuite/>')
        (self.root / 'ci-bundle-metrics.json').write_text('{broken')
        available, errors = prepare('frontend', self.root, self.stage,
                                    {'TEST_OUTCOME': 'success', 'BUILD_OUTCOME': 'success'})
        self.assertFalse(available)
        self.assertEqual(len(errors), 2)

    def test_redaction_keeps_multiline_diagnostics(self):
        value = 'password="two words"\nAuthorization: Bearer abc\n{"token": "private"}\nexpected 1 got 2'
        cleaned = redact(value)
        for secret in ('two words', 'abc', 'private'):
            self.assertNotIn(secret, cleaned)
        self.assertIn('\nexpected 1 got 2', cleaned)


if __name__ == '__main__':
    unittest.main()
