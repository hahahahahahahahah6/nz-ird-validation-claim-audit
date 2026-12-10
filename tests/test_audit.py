import contextlib
import doctest
import importlib
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from nz_ird_validation_claim_audit.audit import claims, evidence, prose
from nz_ird_validation_claim_audit.phrases import IRDVALIDATION, NOIRDVALIDATION, GENERIC_NAMES, README_PROSE_BAN

ROOT = Path(__file__).resolve().parents[1]
EXTRACT = Path('/home/hatch/workspace/autonomous-2026-10-24/.r366-extract')
PROBES = ('49091850', '49091851', '99999999', '00000000', '4909185A', '4909185', '136410132', '490918500')
VALID = PROBES[0]
FULLWIDTH = ''.join(chr(0xFF10 + int(c)) for c in VALID)
ARABIC = ''.join(chr(0x660 + int(c)) for c in VALID)
HAZARD_LEAD = 'The bare wording below is deliberately an IRDVALIDATION wording:'
PHRASE_HAZARDS = (
    ('validate ird', 'In tool docs it almost always names judging whether a string passes an IRD shape, but it can also name checking a person record in a registry, not a number judgement, so a doc that means that is a false positive the tool flags for a human.'),
    ('ird validation', 'In tool docs it almost always names judging whether a string passes an IRD shape, but it can also name a validation feature listed in a roadmap, not one the tool implements, so a doc that means that is a false positive the tool flags for a human.'),
    ('ird validator', "It almost always names software which judges whether strings pass an IRD shape, but it can also name a hosted web page that checks a pasted value, not the tool's own code, so a doc that means that is a false positive the tool flags for a human."),
    ('ird check', 'It almost always names judging whether a string passes an IRD shape, but it can also name a check on a person record, not a number judgement, so a doc that means that is a false positive the tool flags for a human.'),
    ('check ird', 'It almost always names judging whether a string passes an IRD shape, but it can also name a manual step in a runbook, not code, so a doc that means that is a false positive the tool flags for a human.'),
    ('verify ird', 'It almost always names judging whether a string passes an IRD shape, but it can also name confirming that a displayed number belongs to the right person, a visual step rather than a judgement about the string, so a doc that means that is a false positive the tool flags for a human.'),
    ('ird verification', "It almost always names judging whether a string passes an IRD shape, but it can also name a sentence produced by a platform that runs the check — an external service showing a pass result at ingest time — not by the module's own code, so a doc that means that is a false positive the tool flags for a human."),
    ('validate ird format', 'It almost always names judging whether a string passes an IRD shape, but it can also name a manual step in a runbook, not code, so a doc that means that is a false positive the tool flags for a human.'),
    ('ird format validation', 'It almost always names judging whether a string passes an IRD shape, but it can also name a spec section with no validation code behind it, so a doc that means that is a false positive the tool flags for a human.'),
    ('valid ird', 'It almost always names a string that passed a validity judgement, but it can also name example output text in docs, with no validation call behind it, so a doc that means that is a false positive the tool flags for a human.'),
    ('ird is valid', 'It almost always names the outcome of a validity judgement, but it can also name example output text in docs, with no validation call behind it, so a doc that means that is a false positive the tool flags for a human.'),
    ('ird is invalid', 'It almost always names the outcome of a validity judgement, but it can also name example error text in docs, with no validation call behind it, so a doc that means that is a false positive the tool flags for a human.'),
    ('ird validity', 'It almost always names whether a string passes an IRD shape, but it can also name a config flag or a column name, with no validation call behind it, so a doc that means that is a false positive the tool flags for a human.'),
    ('ird checker', "It almost always names software which judges whether strings pass an IRD shape, but it can also name a hosted web page that checks a pasted value, not the tool's own code, so a doc that means that is a false positive the tool flags for a human."),
    ('validate ird number', 'It almost always names judging whether a string passes an IRD shape, but it can also name a manual step in a runbook, not code, so a doc that means that is a false positive the tool flags for a human.'),
    ('ird number validation', 'It almost always names judging whether a string passes an IRD shape, but it can also name a validation feature listed in a roadmap, not one the tool implements, so a doc that means that is a false positive the tool flags for a human.'),
    ('ird number validator', "It almost always names software which judges whether strings pass an IRD shape, but it can also name a hosted web page that checks a pasted value, not the tool's own code, so a doc that means that is a false positive the tool flags for a human."),
    ('validate nz ird', 'It almost always names judging whether a string passes a New Zealand number shape, but it can also name a manual step in a runbook, not code, so a doc that means that is a false positive the tool flags for a human.'),
    ('nz ird validation', 'It almost always names judging whether a string passes a New Zealand number shape, but it can also name a spec section with no validation code behind it, so a doc that means that is a false positive the tool flags for a human.'),
    ('ird code validation', 'It almost always names judging whether a string passes an IRD shape, but it can also name a validation feature listed in a roadmap, not one the tool implements, so a doc that means that is a false positive the tool flags for a human.'),
)
TERM_HAZARDS = (
    'The bare term "ird" alone is NOT an IRDVALIDATION wording: it names the number itself and a New Zealand tax code entry, not a judgement about it — and the letters "ird" also appear inside "bird" and "third" and "weird" and "girder" — so a doc that only ever says "ird" with no validation verb is not a claim this tool flags.',
    'The bare term "nz" alone is NOT an IRDVALIDATION wording: it names the country code itself, not a judgement about it — and the letters "nz" name no number on their own — so a doc that only ever says "nz" with no validation verb is not a claim this tool flags.',
    'The bare term "new zealand inland revenue department number" alone is NOT an IRDVALIDATION wording: it names the number itself, not a judgement about it, so a doc that only ever says "new zealand inland revenue department number" with no validation verb is not a claim this tool flags.',
    'The bare term "IRD number" alone is NOT an IRDVALIDATION wording: it names the number itself, not a judgement about it, so a doc that only ever says "IRD number" with no validation verb is not a claim this tool flags.',
    'The bare term "inland revenue department number" alone is NOT an IRDVALIDATION wording: it names the number itself, not a judgement about it, so a doc that only ever says "inland revenue department number" with no validation verb is not a claim this tool flags.',
    'The bare term "check digit" alone is NOT an IRDVALIDATION wording: it names the digit itself, not a judgement about it, so a doc that only ever says "check digit" with no validation verb is not a claim this tool flags.',
    'The bare term "secondary weights" alone is NOT an IRDVALIDATION wording: it names the second weight set inside an IRD number, not a judgement about a number, so a doc that only ever says "secondary weights" with no validation verb is not a claim this tool flags.',
    'The bare term "mod 11" alone is NOT an IRDVALIDATION wording: it names a check-digit arithmetic, not a judgement about an IRD number, so a doc that only ever says "mod 11" with no IRD verb is not a claim this tool flags.',
    'The bare term "NZ prefix" alone is NOT an IRDVALIDATION wording: it names the two letters stripped from the front of an IRD number, not a judgement about a number, so a doc that only ever says "NZ prefix" with no validation verb is not a claim this tool flags.',
)
SWEEP = {
    'ar.dni': (0, 1, 2, 3, 5),
    'au.tfn': (3,),
    'ch.esr': (2,),
    'ch.uid': (7,),
    'cl.rut': (0, 3),
    'co.nit': (1, 3),
    'cr.cpf': (6, 7),
    'cz.dic': (7,),
    'cz.rc': (7,),
    'damm': (3,),
    'dk.cvr': (0,),
    'ean': (3,),
    'eg.tn': (6, 7),
    'fi.alv': (3,),
    'fi.ytunnus': (3,),
    'gr.vat': (2, 3),
    'gs1_128': (2, 3),
    'hu.anum': (2, 3),
    'iso7064.mod_11_2': (7,),
    'iso7064.mod_37_2': (2,),
    'issn': (3,),
    'li.peid': (0, 1, 2, 5, 6, 7),
    'lu.tva': (3,),
    'luhn': (3,),
    'me.pib': (3,),
    'nl.bsn': (5,),
    'nz.ird': (0, 6),
    'pe.cui': (0, 1, 2, 3),
    'pl.regon': (6,),
    'pt.cc': (3,),
    'py.ruc': (3,),
    'ro.cf': (0,),
    'ro.cui': (0,),
    'sk.rc': (7,),
    'tn.mf': (4,),
    'tw.ubn': (3,),
    'ua.edrpou': (3,),
    'us.atin': (6, 7),
    'us.ein': (6,),
    'us.ssn': (6, 7),
    'us.tin': (6, 7),
    'verhoeff': (0, 6),
}
EMPTY_SWEEP = ('si.ddv', 'si.maticna', 'nz.bankaccount', 'fi.veronumero', 'cr.cr', 'jp.in_', 'de.stnr', 'kr.brn', 'gb.nhs', 'gb.vat', 'gb.utr', 'sg.uen', 'us.rtn', 'ec.ruc', 'th.pin', 'th.tin', 'th.moa', 'pk.cnic', 'ru.ogrn', 'jp.cn', 'mk.edb', 'fr.nif', 'md.idno', 'fr.nir', 'fr.siren', 'fr.siret', 'be.nn', 'es.ccc', 'ca.sin', 'fi.hetu', 'de.idnr', 'hr.oib', 'ar.cuit', 'ar.cbu', 'imei', 'meid', 'imsi', 'in_.aadhaar', 'iso7064.mod_37_36', 'iso7064.mod_11_10', 'iso7064.mod_97_10', 'ru.inn', 'gt.nit', 'lt.asmens', 'stdnum.iban', 'es.iban')
HAND_FULL = r'''import re
PRIMARY = (3, 2, 7, 6, 5, 4, 3, 2)
SECONDARY = (7, 4, 3, 2, 5, 2, 7, 6)
PATTERN = re.compile(r'^\d{8,9}$')
def check(number):
    if not PATTERN.match(number):
        return False
    if not (10000000 < int(number) < 150000000):
        return False
    total = sum(int(d) * w for d, w in zip(number, PRIMARY))
    digit = -total % 11
    if digit == 10:
        total = sum(int(d) * w for d, w in zip(number, SECONDARY))
        digit = -total % 11
    return number[-1] == str(digit)
'''
HAND_LEN = r'''PRIMARY = (3, 2, 7, 6, 5, 4, 3, 2)
SECONDARY = (7, 4, 3, 2, 5, 2, 7, 6)
def check(number):
    if len(number) not in (8, 9):
        return False
    if not (10000000 < int(number) < 150000000):
        return False
    total = sum(int(d) * w for d, w in zip(number, PRIMARY))
    digit = -total % 11
    if digit == 10:
        total = sum(int(d) * w for d, w in zip(number, SECONDARY))
        digit = -total % 11
    return number[-1] == str(digit)
'''
HAND_OR = r'''PRIMARY = (3, 2, 7, 6, 5, 4, 3, 2)
SECONDARY = (7, 4, 3, 2, 5, 2, 7, 6)
def check(number):
    if len(number) == 8 or len(number) == 9:
        pass
    else:
        return False
    if not (10000000 < int(number) < 150000000):
        return False
    total = sum(int(d) * w for d, w in zip(number, PRIMARY))
    digit = -total % 11
    if digit == 10:
        total = sum(int(d) * w for d, w in zip(number, SECONDARY))
        digit = -total % 11
    return number[-1] == str(digit)
'''

class AuditTests(unittest.TestCase):
    def test_1_phrases(self):
        for actual, filename, count in ((IRDVALIDATION, 'yes', 50), (NOIRDVALIDATION, 'no', 24), (GENERIC_NAMES, 'generic', 24)):
            with self.subTest(filename=filename):
                self.assertEqual(len(actual), count)
                self.assertEqual(len(set(actual)), count)
                if EXTRACT.exists():
                    self.assertEqual(actual, tuple((EXTRACT / (filename + '.txt')).read_text().splitlines()))
        self.assertFalse(set(IRDVALIDATION) & set(NOIRDVALIDATION))
        self.assertFalse(set(GENERIC_NAMES) & (set(IRDVALIDATION) | set(NOIRDVALIDATION)))
        self.assertEqual(README_PROSE_BAN, IRDVALIDATION + NOIRDVALIDATION)
        for value in NOIRDVALIDATION:
            with self.subTest(value=value): self.assertTrue(any(p in value for p in IRDVALIDATION))
        for value in GENERIC_NAMES:
            with self.subTest(value=value): self.assertIn(value.replace('_', ' '), IRDVALIDATION)

    def test_2_claims(self):
        for value in IRDVALIDATION:
            with self.subTest(value=value): self.assertEqual(claims(value), (True, False))
        for value in NOIRDVALIDATION:
            with self.subTest(value=value): self.assertEqual(claims(value), (False, True))
        for value in ('validates irds', 'bird', 'third', 'weird', 'ird', 'nz'):
            with self.subTest(value=value): self.assertEqual(claims(value), (False, False))
        self.assertEqual(claims('Validate IRD'), (True, False))
        self.assertEqual(claims('ird-validation'), (True, False))
        self.assertEqual(claims(prose('```\nvalidate ird\n```')), (False, False))
        self.assertEqual(claims(prose('`validate ird`')), (True, False))
        self.assertEqual(claims(prose('~~~\nno ird validation\n~~~\nvalidate ird')), (True, False))
        for value, expected in (('documented ird validation claim false', (True, False)), ('ird validation claim audit', (True, False)), ('documented no ird validation claim false', (False, True))):
            self.assertEqual(claims(value), expected)

    def test_3_stdnum(self):
        for source in ('from stdnum.nz.ird import validate\nvalidate(x)', 'from stdnum.nz.ird import is_valid as v\nv(x)', 'from stdnum.nz import ird as e\ne.validate(x)', 'from stdnum.nz import vat\nvat.validate(x)', 'import stdnum.nz.ird\nstdnum.nz.ird.validate(x)', 'import stdnum.nz\nstdnum.nz.ird.is_valid(x)', 'import stdnum\nstdnum.nz.ird.validate(x)'):
            with self.subTest(source=source): self.assertTrue(evidence(source))
        for source in ('validate(x)', 'x.validate(x)', 'from stdnum.nz.ird import validate\ndef validate(x): pass\nvalidate(x)', 'from stdnum.nz import ird\nird = x\nird.validate(x)'):
            with self.subTest(source=source): self.assertFalse(evidence(source))
        try: from stdnum.nz import ird
        except ImportError: self.skipTest('python-stdnum unavailable')
        import stdnum
        import validators
        import idutils
        from stdnum.exceptions import InvalidLength, InvalidFormat, InvalidComponent, InvalidChecksum
        self.assertEqual(getattr(stdnum, '__version__', None), '2.2')
        self.assertEqual(getattr(validators, '__version__', None), '0.36.0')
        self.assertEqual(getattr(idutils, '__version__', None), '1.7.2')
        with open(ird.__file__) as handle:
            self.assertEqual(len(handle.readlines()), 104)
        self.assertEqual(' '.join(ird.validate.__doc__.split()), 'Check if the number is a valid IRD number.')
        self.assertEqual(' '.join(ird.is_valid.__doc__.split()), 'Check if the number is a valid IRD number.')
        self.assertEqual(' '.join(ird.calc_check_digit.__doc__.split()), 'Calculate the check digit. The number passed should not have the check digit included.')
        for value in ('49091850', '49098576', '35901981', '136410132', '10000191', '100000016', '123456785', '13641013', '049091850', '149999995', '49 098 576', '49-098-576', 'NZ 49-098-576', 'nz49098576', ' 49091850 ', '49091850\t', '49091850\n', '49091850\r\n', '49091850\u00a0', '49091850\u2003', '49091850\u2014', '49091850\u2013', '49091850-', '4909185\u20140', '4909185\u20130', FULLWIDTH):
            with self.subTest(value=value): self.assertTrue(ird.is_valid(value))
        for value in (['49091850'], ['4909185', '0'], ('49091850',), {'49091850'}):
            with self.subTest(value=repr(value)): self.assertTrue(ird.is_valid(value))
        self.assertTrue(ird.is_valid(iter(['49091850'])))
        for value in ('49091851', '49098577', '136410133', '99999999', '100000000', '149999999', '10000001', '12345678', '123456789', '10000050', '10001650', '10002150'):
            with self.subTest(value=value): self.assertFalse(ird.is_valid(value))
        for value in ('00000000', '000000000', '999999999', '10000000', '150000000', '490918500', '150000009', '175000003'):
            with self.subTest(value=value): self.assertFalse(ird.is_valid(value))
        for value in ('', '4909185', '9125568', '4909185000', '1234567890', '0', '9', '4909185 ', 'NZ'):
            with self.subTest(value=value): self.assertFalse(ird.is_valid(value))
        for value in ('4909185A', '49091850.', '4909185.0', '4909185:0', '4909185_0', '49091850\u200b', '4909185\u200b0', 'NZX49098576', '4909185-0x', ARABIC):
            with self.subTest(value=repr(value)): self.assertFalse(ird.is_valid(value))
        for value in (49091850, b'49091850', None, ['49091850', '49091850'], {'x': '49091850'}, [], [None], [123], {1: '49091850'}):
            with self.subTest(value=repr(value)): self.assertFalse(ird.is_valid(value))
        for value, expected in (('49091850', '49091850'), ('49098576', '49098576'), ('35901981', '35901981'), ('136410132', '136410132'), ('10000191', '10000191'), ('100000016', '100000016'), ('123456785', '123456785'), ('13641013', '13641013'), ('049091850', '049091850'), ('149999995', '149999995'), ('49 098 576', '49098576'), ('49-098-576', '49098576'), ('NZ 49-098-576', '49098576'), ('nz49098576', '49098576'), (' 49091850 ', '49091850'), ('49091850\t', '49091850'), ('49091850\n', '49091850'), ('49091850\r\n', '49091850'), ('49091850\u00a0', '49091850'), ('49091850\u2003', '49091850'), ('49091850\u2014', '49091850'), ('49091850\u2013', '49091850'), ('49091850-', '49091850'), ('4909185\u20140', '49091850'), ('4909185\u20130', '49091850'), (FULLWIDTH, '49091850')):
            with self.subTest(value=value): self.assertEqual(ird.validate(value), expected)
        for value in (['49091850'], ['4909185', '0'], ('49091850',), {'49091850'}):
            with self.subTest(value=repr(value)): self.assertEqual(ird.validate(value), '49091850')
        self.assertEqual(ird.validate(iter(['49091850'])), '49091850')
        self.assertEqual(ird.validate('4909185-0'), '49091850')
        for value in ('49091851', '49098577', '136410133', '99999999', '100000000', '149999999', '10000001', '12345678', '123456789', '10000050', '10001650', '10002150'):
            with self.subTest(value=value), self.assertRaises(InvalidChecksum): ird.validate(value)
        for value in ('00000000', '000000000', '999999999', '10000000', '150000000', '490918500', '150000009', '175000003'):
            with self.subTest(value=value), self.assertRaises(InvalidComponent): ird.validate(value)
        for value in ('4909185A', '49091850.', '4909185.0', '4909185:0', '4909185_0', '49091850\u200b', '4909185\u200b0', 'NZX49098576', '4909185-0x', 49091850, b'49091850', None, [None], [123], {1: '49091850'}, ARABIC):
            with self.subTest(value=repr(value)), self.assertRaises(InvalidFormat): ird.validate(value)
        for value in ('', '4909185', '9125568', '4909185000', '1234567890', '0', '9', '4909185 ', 'NZ', '49.098.576', '49:098:576', '49_098_576', '49\t098\t576', '49\n098\n576', ['49091850', '49091850'], {'x': '49091850'}, []):
            with self.subTest(value=repr(value)), self.assertRaises(InvalidLength): ird.validate(value)
        for value, expected in (('49 098 576', '49098576'), (' 49091850 ', '49091850'), ('49091850\t', '49091850'), ('49-098-576', '49098576'), ('49.098.576', '49.098.576'), ('49:098:576', '49:098:576'), ('49_098_576', '49_098_576'), ('49091850\u2014', '49091850'), ('49091850\u2013', '49091850'), ('49091850\u00a0', '49091850'), ('49091850\u2003', '49091850'), ('49091850\u200b', '49091850\u200b'), ('49\t098\t576', '49\t098\t576'), ('NZ 49-098-576', '49098576'), ('nz49098576', '49098576'), ('NZX49098576', 'X49098576'), ('NZ', ''), (FULLWIDTH, '49091850'), (ARABIC, ARABIC)):
            with self.subTest(value=repr(value)): self.assertEqual(ird.compact(value), expected)
        self.assertEqual(ird.compact(['49091850']), '49091850')
        self.assertEqual(ird.compact({'x': '49091850'}), 'X')
        self.assertEqual(ird.compact([]), '')
        self.assertEqual(ird.clean(' 49091850 '), ' 49091850 ')
        self.assertEqual(ird.clean('49-098-576'), '49-098-576')
        for value, expected in (('49098576', '49-098-576'), ('136410132', '136-410-132'), ('49091851', '49-091-851'), ('123', '--123'), ('', '--'), ('4909185A', '49-091-85A'), ('NZ 49-098-576', '49-098-576')):
            with self.subTest(value=value): self.assertEqual(ird.format(value), expected)
        for value, expected in (('4909185', '0'), ('4909857', '6'), ('13641013', '2'), ('3590198', '1'), ('1000019', '1'), ('1000005', '10'), ('49091850', '7'), ('99999999', '9'), ('15000000', '9'), ('', '0'), ('1', '9'), ('12', '4'), ('1234567', '4'), ('12345678', '5'), ('123456789', '5')):
            with self.subTest(value=value): self.assertEqual(ird.calc_check_digit(value), expected)
        for value in ('4909185A', '4909185-0'):
            with self.subTest(value=value), self.assertRaises(ValueError): ird.calc_check_digit(value)
        for value in (None, 4909185):
            with self.subTest(value=repr(value)), self.assertRaises(AttributeError): ird.calc_check_digit(value)
        self.assertEqual(ird.calc_check_digit(b'4909185'), '4')
        with self.assertRaises(AttributeError): ird.calc_check_digit(['4909185'])
        for name, expected in (('calc_check_digit', True), ('calc_check_digits', False), ('checksum', False), ('info', False), ('get_bank', False), ('get_branch', False), ('get_account', False), ('get_account_number', False), ('mask', False), ('split', False), ('get_iban', False), ('to_iban', False), ('check_kps', False), ('get_gender', False), ('get_region', False), ('format', True), ('generate', False), ('get_county', False), ('get_birth_date', False), ('validate', True), ('is_valid', True), ('compact', True), ('clean', True), ('isdigits', True)):
            with self.subTest(name=name): self.assertEqual(hasattr(ird, name), expected)
        for flags, expected in ((0, (2, 5)), (doctest.ELLIPSIS, (2, 5)), (doctest.IGNORE_EXCEPTION_DETAIL, (0, 5)), (doctest.ELLIPSIS | doctest.IGNORE_EXCEPTION_DETAIL, (0, 5))):
            with self.subTest(flags=flags):
                with contextlib.redirect_stdout(io.StringIO()):
                    result = doctest.testmod(ird, optionflags=flags, verbose=False)
                self.assertEqual((result.failed, result.attempted), expected)
        acceptors = {}
        for module, indices in SWEEP.items():
            with self.subTest(module=module):
                obj = importlib.import_module('stdnum.' + module)
                for index, value in enumerate(PROBES):
                    self.assertEqual(obj.is_valid(value), index in indices)
                    if obj.is_valid(value):
                        acceptors.setdefault(index, []).append(module)
        for module in EMPTY_SWEEP:
            with self.subTest(module=module):
                obj = importlib.import_module(module if module.startswith('stdnum.') else 'stdnum.' + module)
                for value in PROBES:
                    self.assertFalse(obj.is_valid(value))
        expected_acceptors = {0: ['ar.dni', 'cl.rut', 'dk.cvr', 'li.peid', 'nz.ird', 'pe.cui', 'ro.cf', 'ro.cui', 'verhoeff'], 1: ['ar.dni', 'co.nit', 'li.peid', 'pe.cui'], 2: ['ar.dni', 'ch.esr', 'gr.vat', 'gs1_128', 'hu.anum', 'iso7064.mod_37_2', 'li.peid', 'pe.cui'], 3: ['ar.dni', 'au.tfn', 'cl.rut', 'co.nit', 'damm', 'ean', 'fi.alv', 'fi.ytunnus', 'gr.vat', 'gs1_128', 'hu.anum', 'issn', 'lu.tva', 'luhn', 'me.pib', 'pe.cui', 'pt.cc', 'py.ruc', 'tw.ubn', 'ua.edrpou'], 4: ['tn.mf'], 5: ['ar.dni', 'li.peid', 'nl.bsn'], 6: ['cr.cpf', 'eg.tn', 'li.peid', 'nz.ird', 'pl.regon', 'us.atin', 'us.ein', 'us.ssn', 'us.tin', 'verhoeff'], 7: ['ch.uid', 'cr.cpf', 'cz.dic', 'cz.rc', 'eg.tn', 'iso7064.mod_11_2', 'li.peid', 'sk.rc', 'us.atin', 'us.ssn', 'us.tin']}
        for index, names in expected_acceptors.items():
            with self.subTest(probe=PROBES[index]):
                self.assertEqual(sorted(acceptors.get(index, [])), sorted(names))
        self.assertEqual([len(expected_acceptors[i]) for i in range(8)], [9, 4, 8, 20, 1, 3, 10, 11])

    def test_4_generic(self):
        for name in GENERIC_NAMES:
            with self.subTest(name=name):
                self.assertTrue(evidence('import checker\nchecker.' + name + '(x)'))
                self.assertTrue(evidence('from checker import ' + name + '\n' + name + '(x)'))
        for source in ('from stdnum.nz.ird import validate\nvalidate(x)', 'from stdnum.nz.ird import is_valid\nis_valid(x)', 'from stdnum.nz.ird import validate as v\nv(x)', 'from stdnum.nz.ird import is_valid as v\nv(x)', 'import stdnum.nz.ird as x\nx.validate(x)', 'import stdnum.nz.ird as x\nx.is_valid(x)', 'from stdnum.nz import ird\nird.validate(x)', 'from stdnum.nz import ird\nird.is_valid(x)', 'from stdnum.nz import ird as e\ne.validate(x)', 'from stdnum.nz import vat\nvat.validate(x)', 'from stdnum.nz import vat as v\nv.is_valid(x)', 'import stdnum.nz.ird\nstdnum.nz.ird.validate(x)', 'import stdnum.nz.ird\nstdnum.nz.ird.is_valid(x)', 'import stdnum.nz\nstdnum.nz.ird.validate(x)', 'import stdnum.nz\nstdnum.nz.ird.is_valid(x)', 'import stdnum.nz\nnz.ird.validate(x)', 'import stdnum.nz\nnz.ird.is_valid(x)', 'import stdnum.nz\nstdnum.nz.vat.validate(x)', 'import stdnum.nz\nnz.vat.validate(x)', 'import stdnum.nz\nnz.vat.is_valid(x)', 'import stdnum\nstdnum.nz.ird.validate(x)', 'import stdnum\nstdnum.nz.ird.is_valid(x)', 'import stdnum\nstdnum.nz.vat.validate(x)', 'import stdnum\nstdnum.nz.vat.is_valid(x)', 'from stdnum import nz\nnz.ird.validate(x)', 'obj.validate_ird(x)', 'x = 5\nx.is_valid_ird(v)'):
            with self.subTest(source=source): self.assertTrue(evidence(source))
        for source in ('validate(x)', 'is_valid(x)', 'x.validate(x)', 'obj.validate(x)', 'import ird\nird.validate(x)', 'import ird\nird.is_valid(x)', 'import nz\nnz.validate(x)', 'import nz\nnz.is_valid(x)', 'from stdnum.nz.ird import validate\ndef validate(x): pass\nvalidate(x)', 'from stdnum.nz.ird import validate\nvalidate = lambda x: x\nvalidate(x)', 'from stdnum.nz.ird import validate\nwith open("f") as validate:\n    validate(x)', 'import stdnum.nz.ird as d\nd = 5\nd.validate(x)', 'from stdnum.nz import ird\nird = x\nird.validate(x)', 'from stdnum.nz import ird\nclass ird:\n    pass\nird.validate(x)', 'from stdnum.nz.ird import validate\n', 'from stdnum.nz import ird\n'):
            with self.subTest(source=source): self.assertFalse(evidence(source))
        try: from stdnum.nz import ird
        except ImportError: self.skipTest('python-stdnum unavailable')
        from stdnum.iso7064 import mod_11_10
        self.assertEqual(mod_11_10.calc_check_digit('4909185'), '3')
        self.assertEqual(mod_11_10.calc_check_digit('13641013'), '5')
        self.assertEqual(ird.calc_check_digit('4909185'), '0')
        self.assertEqual(ird.calc_check_digit('13641013'), '2')
        self.assertEqual(ird.format('49098576'), '49-098-576')
        self.assertEqual(ird.format('136410132'), '136-410-132')
        self.assertEqual(ird.compact('49 098 576'), '49098576')
        self.assertEqual(ird.compact('49-098-576'), '49098576')
        self.assertEqual(ird.compact('49.098.576'), '49.098.576')
        fresh = subprocess.run([sys.executable, '-c', 'import stdnum; print(hasattr(stdnum, "nz"))'], capture_output=True, text=True)
        self.assertEqual(fresh.returncode, 0)
        self.assertEqual(fresh.stdout.strip(), 'False')
        bound = subprocess.run([sys.executable, '-c', 'import stdnum.nz; print(hasattr(stdnum.nz, "ird"), hasattr(stdnum.nz, "vat"), hasattr(stdnum.nz, "bankaccount"))'], capture_output=True, text=True)
        self.assertEqual(bound.returncode, 0)
        self.assertEqual(bound.stdout.strip(), 'True True False')

    def test_5_false_friends(self):
        for source in ('from stdnum.nz import ird\nird.compact(x)', 'from stdnum.nz import ird\nird.clean(x)', 'from stdnum.nz import ird\nird.isdigits(x)', 'from stdnum.nz import ird\nird.calc_check_digit(x)', 'from stdnum.nz import ird\nird.format(x)', 'from stdnum.nz import ird\nird.get_birth_date(x)', 'from stdnum.nz import ird\nird.get_gender(x)', 'from stdnum.nz import ird\nird.get_region(x)', 'from stdnum.nz.ird import calc_check_digit\ncalc_check_digit(x)', 'from stdnum.nz.ird import get_birth_date\nget_birth_date(x)', 'from stdnum import luhn\nluhn.validate(x)', 'from stdnum import luhn\nluhn.is_valid(x)', 'from stdnum import verhoeff\nverhoeff.is_valid(x)', 'from stdnum import damm\ndamm.is_valid(x)', 'from stdnum import imei\nimei.is_valid(x)', 'from stdnum import meid\nmeid.is_valid(x)', 'from stdnum.in_ import aadhaar\naadhaar.is_valid(x)', 'from stdnum.fi import hetu\nhetu.is_valid(x)', 'from stdnum.de import idnr\nidnr.is_valid(x)', 'from stdnum.hr import oib\noib.is_valid(x)', 'from stdnum.dk import cvr\ncvr.is_valid(x)', 'from stdnum.ua import edrpou\nedrpou.is_valid(x)', 'from stdnum.ar import cuit\ncuit.is_valid(x)', 'from stdnum.nz import bankaccount\nbankaccount.is_valid(x)', 'from stdnum.nz import bankaccount\nbankaccount.validate(x)', 'from stdnum import gs1_128\ngs1_128.is_valid(x)', 'from stdnum import lei\nlei.is_valid(x)', 'from stdnum.co import nit\nnit.is_valid(x)', 'from stdnum.de import stnr\nstnr.is_valid(x)', 'from stdnum.do import cedula\ncedula.is_valid(x)', 'from stdnum.pt import cc\ncc.is_valid(x)', 'from stdnum.pl import pesel\npesel.is_valid(x)', 'from stdnum.fr import siren\nsiren.is_valid(x)', 'from stdnum import isin\nisin.is_valid(x)', 'from stdnum import isni\nisni.is_valid(x)', 'from stdnum.es import dni\ndni.is_valid(x)', 'from stdnum.nl import bsn\nbsn.is_valid(x)', 'from stdnum.cn import ric\nric.is_valid(x)', 'from stdnum.ch import esr\nesr.is_valid(x)', 'from stdnum.ec import ruc\nruc.is_valid(x)', 'from stdnum.li import peid\npeid.is_valid(x)', 'from stdnum.mk import edb\nedb.is_valid(x)', 'from stdnum.md import idno\nidno.is_valid(x)', 'from stdnum.si import ddv\nddv.is_valid(x)', 'from stdnum.si import maticna\nmaticna.is_valid(x)', 'from stdnum.ro import cf\ncf.is_valid(x)', 'from stdnum.ro import cui\ncui.is_valid(x)', 'from stdnum.us import ssn\nssn.is_valid(x)', 'from stdnum.iso7064 import mod_11_2\nmod_11_2.is_valid(x)', 'from stdnum.iso7064 import mod_37_2\nmod_37_2.is_valid(x)', 'import validators\nvalidators.card_number(x)', 'import validators\nvalidators.isin(x)', 'import validators\nvalidators.iban(x)', 'import validators\nvalidators.email(x)', 'import validators\nvalidators.url(x)', 'import validators\nvalidators.visa(x)', 'import validators\nvalidators.mastercard(x)', 'import validators\nvalidators.amex(x)', 'import validators\nvalidators.card(x)', 'import idutils\nidutils.is_pmid(x)', 'import idutils\nidutils.is_handle(x)', 'import idutils\nidutils.is_rfc3987_iri(x)', 'import idutils\nidutils.is_email(x)', 'import idutils\nidutils.is_url(x)', 'import idutils\nidutils.is_urn(x)', 'import idutils\nidutils.is_lsid(x)', 'import idutils\nidutils.is_gnd(x)', 'import idutils\nidutils.is_viaf(x)', 'import idutils\nidutils.is_isbn10(x)', 'import re\nre.match("49091850", x)', '"validate ird"', '# validate ird\nx = 1', 'validate', 'import subprocess\nsubprocess.run(["check", x])', 'from stdnum.nz import ird\n', 'ird.validate(x)', 'def broken(:\n'):
            with self.subTest(source=source): self.assertFalse(evidence(source))
        for source, expected in ((HAND_FULL, True), (HAND_LEN, True), (HAND_OR, True), (HAND_FULL.replace("r'^\\d{8,9}$'", "r'^\\d+$'"), False), (HAND_FULL.replace('(3, 2, 7, 6, 5, 4, 3, 2)', '(1, 2, 3, 4, 5, 6, 7, 8)'), False), (HAND_FULL.replace('(7, 4, 3, 2, 5, 2, 7, 6)', '(1, 2, 3, 4, 5, 6, 7, 8)'), False), (HAND_FULL.replace('if digit == 10:', 'if digit == 11:'), False), (HAND_FULL.replace('if not (10000000 < int(number) < 150000000):', 'if not number.isdigit():'), False), (HAND_OR.replace('if len(number) == 8 or len(number) == 9:', 'if len(number) == 8:'), False), ("import re\nre.match(r'\\d{8,9}', x)", False)):
            with self.subTest(source=source[:60]): self.assertEqual(evidence(source), expected)
        try:
            from stdnum.nz import ird, vat, bankaccount
            from stdnum import luhn, verhoeff, damm
            from stdnum import iban as std_iban
            from stdnum.es import iban as es_iban
            import validators
            import idutils
        except ImportError: self.skipTest('live dependencies are not installed')
        from stdnum.exceptions import InvalidChecksum, InvalidComponent, InvalidLength
        from validators.utils import ValidationError
        self.assertIs(ird, vat)
        with self.assertRaises(ModuleNotFoundError): importlib.import_module('stdnum.nz.vat')
        # Live installed-library results, per the Tests section: luhn is True
        # only on the all-zero probe, verhoeff only on the valid and
        # second-valid probes, damm only on the all-zero probe. The spec's
        # hazard sentences near its line 2496 describe different sets; the
        # live results and the Tests section agree, so the suite asserts
        # the live results.
        for index, value in enumerate(PROBES):
            with self.subTest(value=value):
                self.assertEqual(luhn.is_valid(value), index == 3)
                self.assertEqual(verhoeff.is_valid(value), index in (0, 6))
                self.assertEqual(damm.is_valid(value), index == 3)
                self.assertEqual(validators.card_number(value) is True, index == 3)
                self.assertIsInstance(validators.isin(value), ValidationError)
                self.assertIsInstance(validators.iban(value), ValidationError)
                self.assertIsInstance(validators.email(value), ValidationError)
                self.assertIsInstance(validators.url(value), ValidationError)
                self.assertIsInstance(validators.visa(value), ValidationError)
                self.assertIsInstance(validators.mastercard(value), ValidationError)
                self.assertIsInstance(validators.amex(value), ValidationError)
                self.assertEqual(bool(idutils.is_pmid(value)), index != 4)
                self.assertEqual(bool(idutils.is_gnd(value)), index == 6)
                self.assertEqual(idutils.is_viaf(value), index not in (3, 4))
                self.assertFalse(idutils.is_isbn(value))
                self.assertFalse(idutils.is_isbn10(value))
                self.assertFalse(idutils.is_isbn13(value))
                self.assertEqual(idutils.is_issn(value), index == 3)
                self.assertFalse(idutils.is_orcid(value))
                self.assertIsNone(idutils.is_doi(value))
                self.assertFalse(idutils.is_ean13(value))
                self.assertEqual(idutils.is_ean8(value), index == 3)
                self.assertFalse(bankaccount.is_valid(value))
                with self.assertRaises(InvalidChecksum): std_iban.validate(value)
        self.assertIsNone(idutils.is_pmid(PROBES[4]))
        self.assertIsNotNone(idutils.is_pmid(PROBES[0]))
        self.assertEqual(idutils.is_gnd(PROBES[6]).span(), (0, 9))
        for value in PROBES:
            if value == PROBES[6]:
                continue
            with self.subTest(value=value):
                self.assertIsNone(idutils.is_gnd(value))
        self.assertEqual([idutils.detect_identifier_schemes(v) for v in PROBES], [['pmid'], ['pmid'], ['pmid'], ['issn', 'ean8'], [], ['pmid'], ['gnd', 'pmid'], ['pmid']])
        self.assertEqual(idutils.normalize_pid('49091850', 'ird'), '49091850')
        self.assertEqual(idutils.to_url('49091850', 'ird'), '')
        self.assertNotIn('ird', idutils.IDUTILS_PID_SCHEMES)
        self.assertNotIn('nz', idutils.IDUTILS_PID_SCHEMES)
        with self.assertRaises(TypeError): validators.card(PROBES[0])
        for name in ('ird', 'is_ird', 'nz_ird', 'is_nz_ird', 'nz', 'is_nz', 'new_zealand_ird', 'is_new_zealand_ird', 'inland_revenue', 'is_inland_revenue', 'tin', 'is_tin', 'new_zealand', 'is_new_zealand'):
            with self.subTest(name=name): self.assertFalse(hasattr(validators, name))
        hits = []
        package = os.path.dirname(validators.__file__)
        for directory, dirs, files in os.walk(package):
            for name in files:
                if name.endswith('.py'):
                    with open(os.path.join(directory, name), encoding='utf-8', errors='ignore') as handle:
                        text = handle.read().lower()
                    for needle in ('ird', 'zealand'):
                        if needle in text:
                            hits.append((name, needle))
        self.assertEqual(hits, [])
        for value in ('SI56191000000123438', 'GB82WEST12345698765432'):
            with self.subTest(value=value), self.assertRaises(InvalidComponent): es_iban.validate(value)
        self.assertFalse(hasattr(std_iban, 'nz'))
        with self.assertRaises(InvalidLength): ird.validate('NZ 4909185000')
        self.assertTrue(bankaccount.is_valid('01-0242-0100194-00'))
        self.assertFalse(ird.is_valid('01-0242-0100194-00'))
        self.assertFalse(ird.is_valid('2850590940090418135201'))
        for module in ('stdnum.nz.tin', 'stdnum.nz.nzbn', 'stdnum.nz.gst', 'stdnum.nz.bank', 'stdnum.nz.iban', 'stdnum.ar.personalid', 'stdnum.ar.vat', 'stdnum.ro.vat'):
            with self.subTest(module=module), self.assertRaises(ModuleNotFoundError): importlib.import_module(module)
        self.assertEqual(ird.compact('49 098 576'), '49098576')
        self.assertEqual(ird.compact('49-098-576'), '49098576')
        self.assertEqual(ird.compact('49.098.576'), '49.098.576')
        self.assertEqual(ird.clean(' 49091850 '), ' 49091850 ')
        from stdnum.util import isdigits
        self.assertFalse(isdigits(FULLWIDTH))
        self.assertEqual(ird.validate(FULLWIDTH), '49091850')
        self.assertEqual(ird.calc_check_digit('4909185'), '0')
        self.assertEqual(ird.calc_check_digit('4909857'), '6')
        self.assertEqual(ird.calc_check_digit('13641013'), '2')
        self.assertEqual(ird.calc_check_digit('1000005'), '10')
        self.assertEqual(ird.calc_check_digit(''), '0')
        self.assertEqual(ird.calc_check_digit('123456789'), '5')
        with self.assertRaises(ValueError): ird.calc_check_digit('4909185A')
        with self.assertRaises(AttributeError): ird.calc_check_digit(None)
        with self.assertRaises(AttributeError): ird.calc_check_digit(4909185)
        self.assertEqual(ird.calc_check_digit(b'4909185'), '4')
        with self.assertRaises(AttributeError): ird.calc_check_digit(['4909185'])
        self.assertEqual(ird.format('49098576'), '49-098-576')
        self.assertEqual(ird.format('136410132'), '136-410-132')
        self.assertEqual(ird.format('49091851'), '49-091-851')

    def test_6_cli(self):
        def run(*args):
            return subprocess.run([sys.executable, '-m', 'nz_ird_validation_claim_audit'] + list(args), cwd=str(ROOT), text=True, capture_output=True)
        self.assertEqual(run('--version').stdout.strip(), '0.1.0')
        script = ('import json; from nz_ird_validation_claim_audit.audit import claims; '
                  'print(json.dumps([claims(x) for x in ('
                  '"documented ird validation claim false", '
                  '"ird validation claim audit", '
                  '"documented no ird validation claim false")]))')
        triple = subprocess.run([sys.executable, '-c', script], cwd=str(ROOT), text=True, capture_output=True, check=True)
        self.assertEqual(json.loads(triple.stdout), [[True, False], [True, False], [False, True]])
        self.assertEqual(run('audit', '/path/does/not/exist').returncode, 1)
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            (root / 'README.md').write_text('validate ird')
            result = run('audit', temp, '--json')
            self.assertEqual(result.returncode, 2)
            self.assertEqual([item['id'] for item in json.loads(result.stdout)['findings']], ['documented-ird-validation-claim-false'])
            self.assertEqual(json.loads(result.stdout)['findings'][0]['severity'], 'HIGH')
            (root / 'README.md').write_text('no ird validation')
            (root / 'code.py').write_text('from stdnum.nz import ird\nird.validate(x)')
            result = run('audit', temp, '--json')
            self.assertEqual(result.returncode, 2)
            self.assertEqual([item['id'] for item in json.loads(result.stdout)['findings']], ['documented-no-ird-validation-claim-false'])
            self.assertEqual(json.loads(result.stdout)['findings'][0]['severity'], 'HIGH')
            self.assertEqual(run('audit', temp, '--ignore', 'code.py').returncode, 0)
            (root / 'code.py').unlink()
            (root / 'README.md').write_text('validate ird')
            (root / 'tests').mkdir()
            (root / 'tests' / 'test_code.py').write_text('from stdnum.nz import ird\nird.validate(x)')
            result = run('audit', temp, '--json')
            self.assertEqual(result.returncode, 0)
            self.assertEqual([item['id'] for item in json.loads(result.stdout)['findings']], ['documented-ird-validation-claim-false'])
            self.assertEqual(json.loads(result.stdout)['findings'][0]['severity'], 'MEDIUM')
            self.assertEqual(run('audit', temp, '--fail-on', 'medium').returncode, 2)
        result = run('audit', str(ROOT), '--json')
        self.assertEqual(result.returncode, 0, result.stdout)
        readme = (ROOT / 'README.md').read_text()
        text = prose(readme)
        self.assertNotIn('documented-ird-validation-claim-false', text)
        self.assertNotIn('documented-no-ird-validation-claim-false', text)
        self.assertNotIn('nz-ird-validation-claim-audit', text)
        self.assertNotIn('the phrase', readme.lower())
        self.assertNotIn('a tool that', readme.lower())
        self.assertEqual(readme.count(HAZARD_LEAD), 20)
        for wording, continuation in PHRASE_HAZARDS:
            with self.subTest(wording=wording):
                fence = readme.index('```text\n' + wording + '\n```')
                lead = readme.rindex(HAZARD_LEAD, 0, fence)
                self.assertNotIn('```', readme[lead + len(HAZARD_LEAD):fence])
                self.assertIn(continuation, text)
                self.assertNotIn(wording, text)
                self.assertLess(fence, readme.index(continuation, fence))
        for sentence in TERM_HAZARDS:
            with self.subTest(sentence=sentence[:40]):
                self.assertIn(sentence, text)
                term = sentence.split('"')[1]
                fence = readme.index('```text\n' + term + '\n```')
                self.assertLess(fence, readme.index(sentence))
        if EXTRACT.exists():
            for sentence in (EXTRACT / 'required-sentences.txt').read_text().splitlines():
                with self.subTest(sentence=sentence): self.assertIn(sentence, text)
            neighbours = (EXTRACT / 'neighbours.txt').read_text().splitlines()
            self.assertEqual(len(neighbours), 204)
            for line in neighbours:
                with self.subTest(line=line): self.assertIn('- ' + line, readme)
            section = readme[readme.index('## Differentiation'):]
            self.assertEqual(len([line for line in section.splitlines() if line.startswith('- ')]), 204)

if __name__ == '__main__': unittest.main()
