import json
import unittest,tempfile,sys
from pathlib import Path
from io import BytesIO
from zipfile import ZipFile
from profiles import LIMIT,bundle,generate,sha,validate_entry,validate_workbuddy,validate_workbuddy_version,workbuddy_entry
from prepare_workbuddy import restore

class Packaging(unittest.TestCase):
    def test_bilingual_fields_checked_in_final_root(self):
        canonical = b'---\nname: private\n---\n# Source heading\nLiteral VERSION in body'
        text = workbuddy_entry(canonical, '2.1.1').decode('utf8')
        good = {'SKILL.md': text.encode('utf8'), 'profile-map.json': b'{"version":"2.1.1"}'}
        output = bundle(good)
        self.assertEqual(validate_workbuddy(output, check_entry=True), sum(map(len,good.values())))
        with ZipFile(BytesIO(output)) as archive:
            fields = validate_entry(archive)
        self.assertEqual(fields['name'],'mwdc-presentation-director')
        self.assertEqual(fields['display_name'],fields['display_name_zh'])
        self.assertEqual(fields['display_name_zh'],'PPT视觉总监')
        self.assertEqual(fields['display_name_en'],'PPT Visual Director')
        self.assertEqual(fields['description_zh'],fields['description'])
        self.assertIn('可编辑',fields['description_zh'])
        self.assertIn('editable PowerPoint',fields['description_en'])
        self.assertIn('Literal VERSION in body',text)
        self.assertEqual(fields['version'],'2.1.1')
        # A correct canonical copy elsewhere in the ZIP cannot mask a defective root.
        decoy = {'release-engine/canonical-entry.md': good['SKILL.md']}
        cases = {'missing root':decoy, 'duplicate basename':{**good,'skill.md':good['SKILL.md']},
                 'stale version':{**good,'profile-map.json':b'{"version":"2.1.0"}'}}
        for key, wrong_value in [
            ('name','PPT视觉总监'), ('display_name_en',fields['display_name_zh']),
            ('description_zh','""'), ('description_en',None), ('author','  '),
        ]:
            old = key+': '+fields[key]+'\n'
            replacement = '' if wrong_value is None else key+': '+wrong_value+'\n'
            cases['wrong '+key]={**good,**decoy,'SKILL.md':text.replace(old,replacement,1).encode('utf8')}
        duplicate = text.replace('display_name_zh:', 'display_name_en: "Other"\ndisplay_name_zh:', 1)
        cases['duplicate field']={**good,'SKILL.md':duplicate.encode('utf8')}
        for detail, members in cases.items():
            with self.subTest(detail=detail), self.assertRaises(ValueError):
                validate_workbuddy(bundle(members), check_entry=True)

    def test_unpacked_limit_counts_every_member(self):
        entry = b'entry'
        manifest = b'manifest'
        fixed = {'SKILL.md': entry, 'profile-map.json': manifest}
        room = LIMIT - len(entry) - len(manifest)
        self.assertEqual(validate_workbuddy(bundle({**fixed, 'examples/x': b'0' * (room - 1)})), LIMIT - 1)
        at_limit = bundle({**fixed, 'examples/x': b'0' * room})
        self.assertLess(len(at_limit), LIMIT)
        with self.assertRaisesRegex(ValueError, 'unpacked size'):
            validate_workbuddy(at_limit)

    def test_marketplace_version_strictly_exceeds_previous_numeric_version(self):
        previous = '2.1.5-rc.1'
        for version in ('', '2.1.5-rc.2', '2.1.5', '2.1.4', '02.1.6', '2.1.6.0'):
            with self.subTest(version=version), self.assertRaises(ValueError):
                validate_workbuddy_version(version, previous)
        self.assertEqual(validate_workbuddy_version('2.1.6', previous), '2.1.6')
        self.assertEqual(validate_workbuddy_version('2.1.10', '2.1.9'), '2.1.10')

    def test_source_tree_roundtrip_and_redistribution_basis(self):
        with tempfile.TemporaryDirectory() as folder:
            tmp=Path(folder);root=tmp/'source';root.mkdir()
            src={'SKILL.md':b'---\nname: sample\n---\n# Entry\nBody','references/deep/table.json':b'{}','examples/project/sample.jpg':b'legacy'}
            records={}
            for n,data in src.items():
                p=root/n;p.parent.mkdir(exist_ok=True,parents=True);p.write_bytes(data)
                records[n]={'origin':'original','basis':'test','sha256':sha(data),'lite':not n.endswith('.jpg')}
            full,wb,note=generate(root,records,'1.9.0-preview.3',workbuddy_version='1.9.1',
                                  previous_workbuddy_version='1.9.0-preview.2')
            raw=tmp/'raw';z=ZipFile(BytesIO(wb));z.extractall(raw)
            self.assertTrue(all(len(Path(n).parts)<=2 for n in z.namelist()))
            self.assertEqual(validate_entry(z, previous_version='1.9.0-preview.2')['version'], '1.9.1')
            self.assertEqual(json.loads(z.read('profile-map.json'))['source_version'], '1.9.0-preview.3')
            self.assertIn('WorkBuddy 发布版本 1.9.1，对应完整版 1.9.0-preview.3。', z.read('SKILL.md').decode())
            out=tmp/'restored';restore(raw,out)
            for n in list(src)[:2]:self.assertEqual((out/n).read_bytes(),src[n])
            self.assertFalse((out/'examples/project/sample.jpg').exists())
            records['references/deep/table.json']['origin']='third-party'
            with self.assertRaisesRegex(ValueError,'redistribution'):generate(root,records,'1.9.1')

if __name__=='__main__':unittest.main()
