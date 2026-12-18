import os
import tempfile
import time
import unittest
from unittest.mock import patch
import engine
from panel_reader import parse_panel
from storage import Store, protect

class CoreTests(unittest.TestCase):
    def test_panel_parser(self):
        result = parse_panel('App No:123\nFull Name:Example Person\nDOB:25 December 1990\nUnknown:ignore\nGender:Female')
        self.assertEqual(list(result), ['App No', 'Full Name', 'DOB', 'Gender'])
        self.assertEqual(result['Full Name'], 'Example Person')
    def test_shortcuts(self):
        self.assertEqual(engine.shortcut_codes('Ctrl+Alt+F12'), [17, 18, 123])
        for bad in ('F12', 'Ctrl+Bad', 'Ctrl+Ctrl+X'):
            with self.assertRaises(ValueError):
                engine.shortcut_codes(bad)

    @unittest.skipUnless(os.name == 'nt', 'Windows DPAPI')
    def test_encrypted_store(self):
        with tempfile.TemporaryDirectory() as d:
            s = Store(os.path.join(d, 'test.db'))
            item = {'profile': 'Personal', 'name': 'Example', 'fields': [{'name': 'Name', 'text': 'Sensitive Ω', 'next': 'Tab'}]}
            ident = s.save(item)
            self.assertEqual(s.list_templates(), [(ident, item)])
            blob = s.db.execute('SELECT payload FROM templates').fetchone()[0]
            self.assertNotIn(b'Sensitive', blob)
            self.assertEqual(protect(protect(b'hello'), True), b'hello')
            s.save(item, ident)
            s.delete(ident)
            self.assertEqual(s.list_templates(), [])
            s.set_setting('speed', 40)
            self.assertEqual(s.setting('speed', 1), 40)
            s.log('done')
            self.assertEqual(len(s.history()), 1)
            s.db.close()

    def test_sequence_and_focus_guard(self):
        events = []
        sent = []
        e = engine.TypingEngine(lambda *args: events.append(args))
        fields = [{'text': 'AΩ', 'next': 'Tab'}, {'text': 'B', 'next': 'None'}]
        with patch.object(e, '_check'), patch.object(engine, 'type_character', side_effect=sent.append), patch.object(engine, 'send_key', side_effect=lambda k: sent.append(k)):
            e._run(fields, 1, 2, 200, 0, 0, [])
        self.assertEqual(sent, ['A', 'Ω', 9, 'B'])
        self.assertEqual(events[-1][0], 'done')

    def test_focus_failure_stops(self):
        events = []
        e = engine.TypingEngine(lambda *args: events.append(args))
        with patch.object(e, '_check', side_effect=RuntimeError('Target lost focus')):
            e._run([{'text': 'secret', 'next': 'Tab'}], 1, 2, 20, 0, 0, [])
        self.assertEqual(events[-1], ('error', 'Target lost focus'))

    def test_stop(self):
        events = []
        e = engine.TypingEngine(lambda *args: events.append(args))
        e.stop()
        e._run([], 1, 2, 20, 0, 1, [])
        self.assertEqual(events[-1][0], 'stopped')

if __name__ == '__main__':
    unittest.main()
