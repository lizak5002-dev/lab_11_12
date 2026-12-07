from django.contrib.auth.models import Group, User
from django.contrib.messages import get_messages
from django.test import Client, TestCase
from django.urls import reverse

from .forms import TeacherForm
from .models import Teacher
from .views import is_admin

VALID_TEACHER_DATA = {
    'last_name': 'Иванова',
    'first_name': 'Анна',
    'second_name': 'Сергеевна',
    'phone_number': '+79123456789',
    'experience': '5',
}

SECOND_VALID_PHONE = '+79987654321'

MISSING = object()
REQUIRED_TEXT_FIELDS = ('last_name', 'first_name', 'phone_number')
REQUIRED_FIELDS = REQUIRED_TEXT_FIELDS + ('experience',)
FORM_FIELDS = {'last_name', 'first_name', 'second_name', 'phone_number', 'experience'}


def make_data(**overrides):
    data = VALID_TEACHER_DATA.copy()
    data.update(overrides)
    return data


def apply_value(data, field, mode, value):
    if mode == 'missing':
        data.pop(field, None)
    else:
        data[field] = value
    return data


def required_cases():
    cases = []
    for field in REQUIRED_FIELDS:
        cases.append((f'R1-MISSING-{field}', field, 'missing', None))
        cases.append((f'R1-EMPTY-{field}', field, 'empty', ''))
    for field in REQUIRED_TEXT_FIELDS:
        cases.append((f'R1-SPACES-{field}', field, 'spaces', '   '))
    return cases


def length_cases():
    specs = [
        ('last_name', 49, True), ('last_name', 50, True), ('last_name', 51, False),
        ('first_name', 49, True), ('first_name', 50, True), ('first_name', 51, False),
        ('second_name', 49, True), ('second_name', 50, True), ('second_name', 51, False),
        ('phone_number', 19, True), ('phone_number', 20, True), ('phone_number', 21, False),
    ]
    cases = []
    for field, length, expected_valid in specs:
        value = ('7' if field == 'phone_number' else 'А') * length
        cases.append((f'R3-{field}-{length}', field, value, expected_valid))
    return cases


def second_name_cases():
    return [
        ('R2-FILLED', 'filled'),
        ('R2-EMPTY', 'empty'),
        ('R2-OMITTED', 'omitted'),
    ]


def experience_cases():
    return [
        ('R4-ZERO', '0', True, 0),
        ('R4-MISSING', MISSING, False, None),
        ('R4-EMPTY', '', False, None),
        ('R4-TEXT', 'опыт', False, None),
        ('R4-FRACTION', '1.5', False, None),
    ]


def make_experience_data(value):
    data = make_data()
    if value is MISSING:
        data.pop('experience', None)
    else:
        data['experience'] = value
    return data


def make_second_name_data(mode):
    data = make_data()
    if mode == 'empty':
        data['second_name'] = ''
    elif mode == 'omitted':
        data.pop('second_name', None)
    return data


def make_field_data(field, value):
    data = make_data()
    if value is MISSING:
        data.pop(field, None)
    else:
        data[field] = value
    return data


NAME_FIELDS = ('last_name', 'first_name', 'second_name')

VALID_NAME_CASES = [
    ('RUSSIAN_YO_LOWER', 'Семёнова'),
    ('RUSSIAN_YO_UPPER', 'Ёжикова'),
    ('LATIN', 'Smith'),
    ('HYPHEN', 'Анна-Мария'),
    ('APOSTROPHE', "О'Коннор"),
    ('HYPHEN_CHAIN', 'Иванова-Петрова'),
    ('OUTER_SPACES', '  Иванова  '),
]

INVALID_NAME_CASES = [
    ('DIGITS_INSIDE', 'Анна123'),
    ('DIGITS_ONLY', '123'),
    ('LEADING_HYPHEN', '-Иванова'),
    ('TRAILING_HYPHEN', 'Иванова-'),
    ('LEADING_APOSTROPHE', "'Анна"),
    ('TRAILING_APOSTROPHE', "Анна'"),
    ('DOUBLE_HYPHEN', 'Анна--Мария'),
    ('DOUBLE_APOSTROPHE', "О''Коннор"),
    ('MIXED_SEPARATORS', "Анна-'Мария"),
    ('INNER_SPACE', 'Анна Мария'),
    ('OTHER_SYMBOL', 'Иванова!'),
    ('HYPHEN_THEN_TRAILING_APOSTROPHE', "Иванова-Петрова'"),
]


def experience_rule_cases():
    return [
        ('R9-NEGATIVE', '-1', False, None),
        ('R9-ZERO', '0', True, 0),
        ('R9-ONE', '1', True, 1),
        ('R9-69', '69', True, 69),
        ('R9-70', '70', True, 70),
        ('R9-71', '71', False, None),
        ('R9-HUGE', '999999999999999999999', False, None),
        ('R9-FRACTION', '1.5', False, None),
        ('R9-TEXT', 'abc', False, None),
    ]


def phone_rule_cases():
    return [
        ('R10-VALID', VALID_TEACHER_DATA['phone_number'], True),
        ('R10-LETTERS', 'abcdef', False),
        ('R10-NO_PLUS', '79991234567', False),
        ('R10-STARTS_8', '89123456789', False),
        ('R10-TOO_SHORT', '+7912345678', False),
        ('R10-TOO_LONG', '+791234567890', False),
        ('R10-INNER_SPACES', '+7 9123456789', False),
        ('R10-BRACKETS', '+7(912)3456789', False),
        ('R10-DASHES', '+7-912-345-67-89', False),
        ('R10-LETTER_IN_DIGITS', '+7912345678a', False),
        ('R10-NON_ASCII_DIGIT', '+7912345678\u0669', False),
    ]


def name_rule_cases():
    for field in NAME_FIELDS:
        for suffix, value in VALID_NAME_CASES:
            yield f'R12-VALID-{field}-{suffix}', field, value, True
        for suffix, value in INVALID_NAME_CASES:
            yield f'R12-INVALID-{field}-{suffix}', field, value, False


class TeacherFormCreationTest(TestCase):
    def test_TF_BASELINE_R2_R3_R4_valid(self):
        form = TeacherForm(data=make_data())
        self.assertTrue(form.is_valid(), form.errors)
        self.assertEqual(form.cleaned_data['last_name'], 'Иванова')
        self.assertEqual(form.cleaned_data['first_name'], 'Анна')
        self.assertEqual(form.cleaned_data['second_name'], 'Сергеевна')
        self.assertEqual(form.cleaned_data['phone_number'], '+79123456789')
        self.assertEqual(form.cleaned_data['experience'], 5)

    def test_TF_R1_required_fields(self):
        for suffix, field, mode, value in required_cases():
            with self.subTest(case_id=f'TF-{suffix}'):
                data = apply_value(make_data(), field, mode, value)
                form = TeacherForm(data=data)
                self.assertFalse(form.is_valid())
                self.assertIn(field, form.errors)

    def test_TF_R2_second_name_optional(self):
        for suffix, mode in second_name_cases():
            with self.subTest(case_id=f'TF-{suffix}'):
                form = TeacherForm(data=make_second_name_data(mode))
                self.assertTrue(form.is_valid(), form.errors)
                if mode == 'filled':
                    self.assertEqual(form.cleaned_data['second_name'], 'Сергеевна')
                else:
                    self.assertIn(form.cleaned_data.get('second_name'), ('', None))

    def test_TF_R3_length_boundaries(self):
        for suffix, field, value, expected_valid in length_cases():
            with self.subTest(case_id=f'TF-{suffix}'):
                form = TeacherForm(data=make_data(**{field: value}))
                if expected_valid:
                    self.assertTrue(form.is_valid(), form.errors)
                    self.assertEqual(form.cleaned_data[field], value)
                else:
                    self.assertFalse(form.is_valid())
                    self.assertIn(field, form.errors)

    def test_TF_R4_experience_integer(self):
        for suffix, value, expected_valid, expected_int in experience_cases():
            with self.subTest(case_id=f'TF-{suffix}'):
                form = TeacherForm(data=make_experience_data(value))
                if expected_valid:
                    self.assertTrue(form.is_valid(), form.errors)
                    self.assertEqual(form.cleaned_data['experience'], expected_int)
                else:
                    self.assertFalse(form.is_valid())
                    self.assertIn('experience', form.errors)

    def test_TF_R5_form_save_persists_data(self):
        form = TeacherForm(data=make_data())
        self.assertTrue(form.is_valid(), form.errors)
        teacher = form.save()
        teacher.refresh_from_db()
        self.assertEqual(Teacher.objects.count(), 1)
        self.assertEqual(teacher.last_name, 'Иванова')
        self.assertEqual(teacher.first_name, 'Анна')
        self.assertEqual(teacher.second_name, 'Сергеевна')
        self.assertEqual(teacher.phone_number, '+79123456789')
        self.assertEqual(teacher.experience, 5)


class TeacherCreateViewTest(TestCase):
    def setUp(self):
        Teacher.objects.all().delete()
        self.create_url = reverse('teacher_create')
        self.list_url = reverse('teacher_list')
        self.login_url = reverse('login')
        admin_group, _ = Group.objects.get_or_create(name='Admin')
        user_group, _ = Group.objects.get_or_create(name='User')
        self.superuser = User.objects.create_superuser(
            'qa_superuser', 'qa_superuser@example.test', 'QaPass123!'
        )
        self.group_admin = User.objects.create_user(
            'qa_group_admin', 'qa_group_admin@example.test', 'QaPass123!'
        )
        self.group_admin.groups.add(admin_group)
        self.regular_user = User.objects.create_user(
            'qa_regular', 'qa_regular@example.test', 'QaPass123!'
        )
        self.regular_user.groups.add(user_group)

    def _fresh_admin_client(self):
        self.client = Client()
        self.client.force_login(self.superuser)

    def _assert_login_redirect(self, response):
        self.assertEqual(response.status_code, 302)
        self.assertTrue(response.url.startswith(self.login_url))
        self.assertIn(self.create_url, response.url)

    def _assert_no_messages(self, response):
        self.assertEqual([str(message) for message in get_messages(response.wsgi_request)], [])

    def _assert_form_data_preserved(self, form, expected):
        self.assertEqual(set(form.data.keys()), set(expected.keys()))
        for key, value in expected.items():
            self.assertEqual(form.data.get(key), value)

    def _assert_invalid_form_response(self, response, field, expected):
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'teachers/form.html')
        form = response.context['form']
        self.assertIsInstance(form, TeacherForm)
        self.assertIn(field, form.errors)
        self._assert_form_data_preserved(form, expected)
        self._assert_no_messages(response)

    def test_TV01_R7_get_form_with_admin_group(self):
        self.client.force_login(self.group_admin)
        response = self.client.get(self.create_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'teachers/form.html')
        form = response.context['form']
        self.assertIsInstance(form, TeacherForm)
        self.assertEqual(set(form.fields), FORM_FIELDS)
        self.assertEqual(Teacher.objects.count(), 0)

    def test_TV02_R5_successful_post(self):
        self.client.force_login(self.superuser)
        response = self.client.post(self.create_url, make_data())
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, self.list_url)
        self.assertEqual(Teacher.objects.count(), 1)
        teacher = Teacher.objects.get()
        self.assertEqual(teacher.last_name, 'Иванова')
        self.assertEqual(teacher.first_name, 'Анна')
        self.assertEqual(teacher.second_name, 'Сергеевна')
        self.assertEqual(teacher.phone_number, '+79123456789')
        self.assertEqual(teacher.experience, 5)
        self.assertEqual(
            [str(message) for message in get_messages(response.wsgi_request)],
            ['Воспитатель успешно добавлен!'],
        )

    def test_TV03_R1_required_fields_invalid_post(self):
        for suffix, field, mode, value in required_cases():
            with self.subTest(case_id=f'TV-{suffix}'):
                Teacher.objects.all().delete()
                self._fresh_admin_client()
                data = apply_value(make_data(), field, mode, value)
                response = self.client.post(self.create_url, data)
                self._assert_invalid_form_response(response, field, data)
                self.assertEqual(Teacher.objects.count(), 0)

    def test_TV04_R2_second_name_post_variants(self):
        for suffix, mode in second_name_cases():
            with self.subTest(case_id=f'TV-{suffix}'):
                Teacher.objects.all().delete()
                self._fresh_admin_client()
                data = make_second_name_data(mode)
                response = self.client.post(self.create_url, data)
                self.assertEqual(response.status_code, 302)
                self.assertEqual(Teacher.objects.count(), 1)
                teacher = Teacher.objects.get()
                if mode == 'filled':
                    self.assertEqual(teacher.second_name, 'Сергеевна')
                else:
                    self.assertIn(teacher.second_name, ('', None))

    def test_TV05_R3_length_boundaries_post(self):
        for suffix, field, value, expected_valid in length_cases():
            with self.subTest(case_id=f'TV-{suffix}'):
                Teacher.objects.all().delete()
                self._fresh_admin_client()
                data = make_data(**{field: value})
                response = self.client.post(self.create_url, data)
                if expected_valid:
                    self.assertEqual(response.status_code, 302)
                    self.assertEqual(Teacher.objects.count(), 1)
                    self.assertEqual(getattr(Teacher.objects.get(), field), value)
                else:
                    self._assert_invalid_form_response(response, field, data)
                    self.assertEqual(Teacher.objects.count(), 0)

    def test_TV06_R4_experience_post(self):
        for suffix, value, expected_valid, expected_int in experience_cases():
            with self.subTest(case_id=f'TV-{suffix}'):
                Teacher.objects.all().delete()
                self._fresh_admin_client()
                data = make_experience_data(value)
                response = self.client.post(self.create_url, data)
                if expected_valid:
                    self.assertEqual(response.status_code, 302)
                    self.assertEqual(Teacher.objects.count(), 1)
                    self.assertEqual(Teacher.objects.get().experience, expected_int)
                else:
                    self._assert_invalid_form_response(response, 'experience', data)
                    self.assertEqual(Teacher.objects.count(), 0)

    def test_TV07_R6_invalid_post_form_state(self):
        self.client.force_login(self.superuser)
        data = make_data(last_name='')
        response = self.client.post(self.create_url, data)
        self._assert_invalid_form_response(response, 'last_name', data)
        self.assertEqual(Teacher.objects.count(), 0)

    def test_TV08_R8_is_admin_uses_admin_group_or_superuser(self):
        self.assertFalse(self.group_admin.is_staff)
        self.assertFalse(self.group_admin.is_superuser)
        self.assertTrue(is_admin(self.group_admin))
        self.assertTrue(is_admin(self.superuser))
        self.assertFalse(is_admin(self.regular_user))

    def test_TV09_R8_anonymous_access(self):
        response = self.client.get(self.create_url)
        self._assert_login_redirect(response)
        response = self.client.post(self.create_url, make_data())
        self._assert_login_redirect(response)
        self.assertEqual(Teacher.objects.count(), 0)

    def test_TV10_R8_regular_user_access(self):
        self.client.force_login(self.regular_user)
        response = self.client.get(self.create_url)
        self._assert_login_redirect(response)
        response = self.client.post(self.create_url, make_data())
        self._assert_login_redirect(response)
        self.assertEqual(Teacher.objects.count(), 0)

    def test_TV11_R8_admin_group_access(self):
        self.client.force_login(self.group_admin)
        response = self.client.get(self.create_url)
        self.assertEqual(response.status_code, 200)
        response = self.client.post(self.create_url, make_data())
        self.assertEqual(response.status_code, 302)
        self.assertEqual(Teacher.objects.count(), 1)

    def test_TV12_R8_superuser_get_access(self):
        self.client.force_login(self.superuser)
        response = self.client.get(self.create_url)
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'teachers/form.html')
        self.assertEqual(Teacher.objects.count(), 0)


class TeacherFormExtendedRulesTest(TestCase):
    def test_TF_R9_experience_range(self):
        for suffix, value, expected_valid, expected_int in experience_rule_cases():
            with self.subTest(case_id=f'TF-{suffix}'):
                form = TeacherForm(data=make_experience_data(value))
                if expected_valid:
                    self.assertTrue(form.is_valid(), form.errors)
                    self.assertEqual(form.cleaned_data['experience'], expected_int)
                else:
                    self.assertFalse(form.is_valid())
                    self.assertIn('experience', form.errors)

    def test_TF_R10_phone_format(self):
        for suffix, value, expected_valid in phone_rule_cases():
            with self.subTest(case_id=f'TF-{suffix}'):
                form = TeacherForm(data=make_field_data('phone_number', value))
                if expected_valid:
                    self.assertTrue(form.is_valid(), form.errors)
                    self.assertEqual(form.cleaned_data['phone_number'], value)
                else:
                    self.assertFalse(form.is_valid())
                    self.assertIn('phone_number', form.errors)

    def test_TF_R11_phone_uniqueness(self):
        Teacher.objects.create(
            last_name='Семёнова',
            first_name='Анна',
            second_name='Сергеевна',
            phone_number=VALID_TEACHER_DATA['phone_number'],
            experience=5,
        )
        with self.subTest(case_id='TF-R11-DUPLICATE'):
            form = TeacherForm(data=make_field_data('phone_number', VALID_TEACHER_DATA['phone_number']))
            self.assertFalse(form.is_valid())
            self.assertIn('phone_number', form.errors)
        with self.subTest(case_id='TF-R11-DIFFERENT'):
            form = TeacherForm(data=make_field_data('phone_number', SECOND_VALID_PHONE))
            self.assertTrue(form.is_valid(), form.errors)
            self.assertEqual(form.cleaned_data['phone_number'], SECOND_VALID_PHONE)

    def test_TF_R12_name_characters(self):
        for case_id, field, value, expected_valid in name_rule_cases():
            with self.subTest(case_id=f'TF-{case_id}'):
                form = TeacherForm(data=make_field_data(field, value))
                if expected_valid:
                    self.assertTrue(form.is_valid(), form.errors)
                    self.assertEqual(form.cleaned_data[field], value.strip())
                else:
                    self.assertFalse(form.is_valid())
                    self.assertIn(field, form.errors)

    def test_TF_R12_second_name_optional(self):
        for suffix, mode in (('EMPTY', 'empty'), ('OMITTED', 'omitted')):
            with self.subTest(case_id=f'TF-R12-SECOND_NAME-{suffix}'):
                form = TeacherForm(data=make_second_name_data(mode))
                self.assertTrue(form.is_valid(), form.errors)


class TeacherCreateExtendedRulesTest(TestCase):
    def setUp(self):
        Teacher.objects.all().delete()
        self.create_url = reverse('teacher_create')
        self.list_url = reverse('teacher_list')
        self.login_url = reverse('login')
        admin_group, _ = Group.objects.get_or_create(name='Admin')
        self.superuser = User.objects.create_superuser(
            'qa_ext_superuser', 'qa_ext_superuser@example.test', 'QaPass123!'
        )
        self.superuser.groups.add(admin_group)

    def _fresh_admin_client(self):
        self.client = Client()
        self.client.force_login(self.superuser)

    def _assert_valid_post(self, response, expected_count=1):
        self.assertEqual(response.status_code, 302)
        self.assertEqual(response.url, self.list_url)
        self.assertEqual(Teacher.objects.count(), expected_count)
        self.assertEqual(
            [str(message) for message in get_messages(response.wsgi_request)],
            ['Воспитатель успешно добавлен!'],
        )

    def _assert_invalid_post(self, response, field, expected, expected_count=0):
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'teachers/form.html')
        form = response.context['form']
        self.assertIsInstance(form, TeacherForm)
        self.assertIn(field, form.errors)
        self.assertEqual(set(form.data.keys()), set(expected.keys()))
        for key, value in expected.items():
            self.assertEqual(form.data.get(key), value)
        self.assertEqual([str(message) for message in get_messages(response.wsgi_request)], [])
        self.assertEqual(Teacher.objects.count(), expected_count)

    def test_TV_R9_experience_range_post(self):
        for suffix, value, expected_valid, expected_int in experience_rule_cases():
            with self.subTest(case_id=f'TV-{suffix}'):
                Teacher.objects.all().delete()
                self._fresh_admin_client()
                data = make_experience_data(value)
                response = self.client.post(self.create_url, data)
                if expected_valid:
                    self._assert_valid_post(response)
                    self.assertEqual(Teacher.objects.get().experience, expected_int)
                else:
                    self._assert_invalid_post(response, 'experience', data)

    def test_TV_R10_phone_format_post(self):
        for suffix, value, expected_valid in phone_rule_cases():
            with self.subTest(case_id=f'TV-{suffix}'):
                Teacher.objects.all().delete()
                self._fresh_admin_client()
                data = make_field_data('phone_number', value)
                response = self.client.post(self.create_url, data)
                if expected_valid:
                    self._assert_valid_post(response)
                    self.assertEqual(Teacher.objects.get().phone_number, value)
                else:
                    self._assert_invalid_post(response, 'phone_number', data)

    def test_TV_R11_phone_uniqueness_post(self):
        Teacher.objects.all().delete()
        self._fresh_admin_client()
        first_response = self.client.post(self.create_url, make_data())
        self._assert_valid_post(first_response)
        existing = Teacher.objects.get()
        snapshot = (
            existing.last_name,
            existing.first_name,
            existing.second_name,
            existing.phone_number,
            existing.experience,
        )

        with self.subTest(case_id='TV-R11-DUPLICATE'):
            self._fresh_admin_client()
            duplicate_data = make_field_data('phone_number', VALID_TEACHER_DATA['phone_number'])
            duplicate_response = self.client.post(self.create_url, duplicate_data)
            self._assert_invalid_post(
                duplicate_response, 'phone_number', duplicate_data, expected_count=1
            )
            existing.refresh_from_db()
            self.assertEqual(
                (
                    existing.last_name,
                    existing.first_name,
                    existing.second_name,
                    existing.phone_number,
                    existing.experience,
                ),
                snapshot,
            )

        with self.subTest(case_id='TV-R11-DIFFERENT'):
            Teacher.objects.all().delete()
            self._fresh_admin_client()
            self.client.post(self.create_url, make_data())
            self.assertEqual(Teacher.objects.count(), 1)
            self._fresh_admin_client()
            other_data = make_field_data('phone_number', SECOND_VALID_PHONE)
            other_response = self.client.post(self.create_url, other_data)
            self._assert_valid_post(other_response, expected_count=2)
            self.assertTrue(Teacher.objects.filter(phone_number=SECOND_VALID_PHONE).exists())

    def test_TV_R12_name_characters_post(self):
        cases = [
            ('R12-VALID-last_name-HYPHEN', 'last_name', 'Иванова-Петрова', True),
            ('R12-VALID-last_name-OUTER_SPACES', 'last_name', '  Иванова  ', True),
            ('R12-INVALID-last_name-TRAILING_APOSTROPHE', 'last_name', "Иванова-Петрова'", False),
            ('R12-VALID-first_name-APOSTROPHE', 'first_name', "О'Коннор", True),
            ('R12-INVALID-first_name-DIGITS', 'first_name', 'Анна123', False),
            ('R12-VALID-second_name-YO', 'second_name', 'Сёмёнова', True),
            ('R12-INVALID-second_name-INNER_SPACE', 'second_name', 'Анна Мария', False),
            ('R12-VALID-second_name-EMPTY', 'second_name', '', True),
            ('R12-OMITTED-second_name', 'second_name', MISSING, True),
        ]
        for case_id, field, value, expected_valid in cases:
            with self.subTest(case_id=f'TV-{case_id}'):
                Teacher.objects.all().delete()
                self._fresh_admin_client()
                data = make_field_data(field, value)
                response = self.client.post(self.create_url, data)
                if expected_valid:
                    self._assert_valid_post(response)
                    teacher = Teacher.objects.get()
                    if field == 'second_name' and value == '':
                        self.assertIn(getattr(teacher, field), ('', None))
                    elif value is not MISSING:
                        self.assertEqual(getattr(teacher, field), value.strip())
                else:
                    self._assert_invalid_post(response, field, data)
