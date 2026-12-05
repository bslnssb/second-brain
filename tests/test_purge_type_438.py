"""第 438 项：关掉某类后的「只删这一类」即时清理。

用户关掉一类文件后，索引里的旧条目要能立刻删掉，而且只能删这一类。
这里守住三件事：
1. 只按本类的扩展名收口，别的类型一条不动（files / docs / doc_rec / bigram / meta 五张表）；
2. 类型还开着时拒绝（删了下次更新又长回来）；
3. 「重建文件名索引」没了，但能力还在 —— update() 里仍有 phase='names' 同步。
"""
import sqlite3
import unittest

import brain


class PurgeTypeTest(unittest.TestCase):
    def setUp(self):
        self._old_con = brain._con
        self._old_cfg = brain._file_types_cfg
        con = sqlite3.connect(':memory:', check_same_thread=False)
        con.executescript('''
            CREATE TABLE files(path TEXT PRIMARY KEY, name TEXT, dir TEXT, ext TEXT,
                               size INTEGER, mtime REAL, descr TEXT);
            CREATE TABLE meta(path TEXT PRIMARY KEY, indexed_at REAL, size INTEGER,
                              mtime REAL, reason TEXT);
            CREATE TABLE doc_rec(id INTEGER PRIMARY KEY, path TEXT, ext TEXT,
                                 z BLOB, n INTEGER);
            CREATE TABLE docs(rowid INTEGER PRIMARY KEY, path TEXT, ext TEXT);
            CREATE TABLE bigram(gram TEXT, rid INTEGER);
        ''')
        rows = [
            ('D:/a/一.pdf', '.pdf', 1), ('D:/a/二.pdf', '.pdf', 2),
            ('D:/a/三.txt', '.txt', 3), ('D:/a/四.docx', '.docx', 4),
        ]
        for path, ext, rid in rows:
            con.execute('INSERT INTO files VALUES(?,?,?,?,?,?,?)',
                        (path, path.split('/')[-1], 'D:/a', ext, 10, 1.0, ''))
            con.execute('INSERT INTO meta VALUES(?,?,?,?,?)', (path, 1.0, 10, 1.0, 'ok'))
            con.execute('INSERT INTO doc_rec VALUES(?,?,?,?,?)', (rid, path, ext, b'', 0))
            con.execute('INSERT INTO docs VALUES(?,?,?)', (rid, path, ext))
            con.execute('INSERT INTO bigram VALUES(?,?)', ('文件', rid))
        con.commit()
        brain._con = con
        self.con = con
        brain._file_types_cfg = lambda *a, **k: {
            g['id']: {'on': False, 'body': False, 'ocr': False} for g in brain.FILE_TYPES}

    def tearDown(self):
        self.con.close()
        brain._con = self._old_con
        brain._file_types_cfg = self._old_cfg

    def _count(self, sql):
        return self.con.execute(sql).fetchone()[0]

    def test_only_this_type_is_removed(self):
        r = brain.purge_type_exts('pdf')
        self.assertTrue(r['ok'], r)
        self.assertEqual(2, r['removed'])
        self.assertEqual(2, r['docs'])
        self.assertEqual(0, self._count("SELECT COUNT(*) FROM files WHERE ext='.pdf'"))
        self.assertEqual(0, self._count("SELECT COUNT(*) FROM doc_rec WHERE ext='.pdf'"))
        self.assertEqual(0, self._count("SELECT COUNT(*) FROM docs WHERE ext='.pdf'"))
        self.assertEqual(0, self._count("SELECT COUNT(*) FROM bigram WHERE rid IN (1,2)"))
        self.assertEqual(0, self._count("SELECT COUNT(*) FROM meta WHERE path LIKE '%.pdf'"))
        # 其它类型原封不动
        self.assertEqual(2, self._count('SELECT COUNT(*) FROM files'))
        self.assertEqual(2, self._count('SELECT COUNT(*) FROM doc_rec'))
        self.assertEqual(2, self._count('SELECT COUNT(*) FROM bigram'))

    def test_refuse_when_type_still_on(self):
        cfg = {g['id']: {'on': True, 'body': True, 'ocr': True} for g in brain.FILE_TYPES}
        brain._file_types_cfg = lambda *a, **k: cfg
        r = brain.purge_type_exts('pdf')
        self.assertFalse(r['ok'])
        self.assertIn('先取消勾选', r['err'])
        self.assertEqual(2, self._count("SELECT COUNT(*) FROM files WHERE ext='.pdf'"))

    def test_unknown_type(self):
        r = brain.purge_type_exts('nope')
        self.assertFalse(r['ok'])

    def test_update_still_rebuilds_names(self):
        """「重建文件名索引」按钮删了，能力必须还在 update() 里。"""
        import inspect
        src = inspect.getsource(brain.update)
        self.assertIn("phase='names'", src)
        self.assertIn('_refresh_names_from_csv', src)


if __name__ == '__main__':
    unittest.main()
