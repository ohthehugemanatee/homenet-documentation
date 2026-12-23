"""Tests for hooks/mariadb/check.sh."""
import os
import re
import subprocess
import tempfile
import unittest

CHECK = os.path.join(os.path.dirname(__file__), '..', '..', '..',
                     'cluster', 'argocd', 'hooks', 'mariadb', 'check.sh')
TABLE_CHECKS = ('mysqlcheck', 'mariadb-check')
TABLE_SQL = re.compile(r'\b(CHECK|REPAIR|OPTIMIZE|ANALYZE)\s+TABLE\b', re.I)


def run_check(mysql_exit):
    with tempfile.TemporaryDirectory() as bindir:
        calls = os.path.join(bindir, 'calls')
        output = '3' if mysql_exit == 0 else 'ERROR 2002 (HY000): no server'
        stubs = {'mysql': 'echo "mysql $*" >> %s\n'
                          'echo "%s"\n'
                          'exit %d' % (calls, output, mysql_exit)}
        for name in TABLE_CHECKS:
            stubs[name] = 'echo "%s $*" >> %s' % (name, calls)
        for name, body in stubs.items():
            path = os.path.join(bindir, name)
            with open(path, 'w') as f:
                f.write('#!/bin/sh\n' + body + '\n')
            os.chmod(path, 0o755)
        with open(CHECK) as f:
            script = f.read()
        done = subprocess.run(
            ['sh', '-c', script], capture_output=True, text=True,
            env={'PATH': bindir + os.pathsep + '/usr/bin:/bin',
                 'MYSQL_ROOT_PASSWORD': 'pw'})
        recorded = ''
        if os.path.exists(calls):
            with open(calls) as f:
                recorded = f.read()
        return done, recorded


class CheckScriptTest(unittest.TestCase):
    def test_a_server_that_answers_passes_without_output(self):
        done, _ = run_check(0)
        self.assertEqual(done.returncode, 0, done.stdout)
        self.assertEqual(done.stdout, '')

    def test_a_server_that_does_not_answer_fails_with_the_reason_last(self):
        done, _ = run_check(1)
        self.assertNotEqual(done.returncode, 0)
        self.assertEqual(done.stdout.splitlines()[-1],
                         'mariadb does not answer a query')

    def test_no_run_scans_tables(self):
        for mysql_exit in (0, 1):
            _, recorded = run_check(mysql_exit)
            for name in TABLE_CHECKS:
                self.assertNotIn(name, recorded)
            self.assertIsNone(TABLE_SQL.search(recorded), recorded)


if __name__ == '__main__':
    unittest.main()
