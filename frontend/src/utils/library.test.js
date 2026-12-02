import test from 'node:test'
import assert from 'node:assert/strict'
import { libraryPreviewForm, filterTagSuggestions, libraryEmptyMessage, insertLibraryBlock, libraryParams, libraryPayload, normalizeTags } from './library.js'
import { formSavePayload, formSnapshot, hasFormChanges, questionNumbers } from './formEditor.js'
import { visibleContent, attemptPages } from './attempt.js'
import { referenceErrors } from './conditions.js'

function example() {
  return { key: 'b1', title: 'Блок', condition: null, questions: [
    { key: 'q1', type: 'single', text: 'Выберите', options: [{ key: 'o1', text: 'Да' }], image: { id: 7, url: '/uploads/image.png' } },
    { key: 'q2', type: 'text', text: 'Почему?', options: [], condition: { match_all: true, items: [{ question: 'q1', operator: 'chosen', option: 'o1' }] } },
    { key: 'q3', type: 'info', text: 'Пояснение', options: [] },
  ] }
}

test('Вставка: уникальные ключи, условия, info и картинка, без изменения источника', () => {
  const source = example(), original = structuredClone(source)
  const form = { is_test: false, blocks: [example()] }
  const snapshot = formSnapshot(form)
  const generated = ['b1', 'q1', 'o1', 'new-block', 'new-q1', 'new-o1', 'new-q2', 'new-info'][Symbol.iterator]()
  const inserted = insertLibraryBlock(source, form.blocks, () => generated.next().value)
  assert.equal(inserted.key, 'new-block')
  assert.deepEqual(inserted.questions.map(q => q.key), ['new-q1', 'new-q2', 'new-info'])
  assert.deepEqual(inserted.questions[1].condition.items[0], { question: 'new-q1', operator: 'chosen', option: 'new-o1' })
  assert.deepEqual(inserted.questions[0].image, source.questions[0].image)
  assert.equal(inserted.questions[2].type, 'info')
  assert.deepEqual(source, original)
  form.blocks.push(inserted)
  assert.equal(hasFormChanges(form, snapshot), true)
  assert.deepEqual(questionNumbers(form.blocks), [[1, 2, null], [3, 4, null]])
  assert.deepEqual(referenceErrors(form.blocks), [])
  const saved = formSavePayload(form)
  assert.equal(saved.blocks[1].questions[0].image_id, 7)
  assert.equal(saved.blocks[1].questions[1].condition.items[0].question, 'new-q1')
  inserted.questions[0].image.url = '/changed'
  assert.equal(source.questions[0].image.url, '/uploads/image.png')
})

test('Повторная вставка и блок без условий получают независимые ключи', () => {
  const block = { key: 'b1', title: null, questions: [{ key: 'q1', type: 'info', text: 'Текст', options: [], image: null }] }
  const first = insertLibraryBlock(block, [])
  const second = insertLibraryBlock(block, [first])
  assert.equal(new Set([first.key, first.questions[0].key, second.key, second.questions[0].key]).size, 4)
  assert.equal(second.questions[0].image, null)
  const invalid = example()
  invalid.questions[1].condition.items[0].question = 'absent'
  assert.throws(() => insertLibraryBlock(invalid, []), /отсутствующий вопрос/)
})

test('Теги: регистр, пробелы, пустые, дубли и границы длины и количества', () => {
  assert.deepEqual(normalizeTags(['  ГеОметрия ', '', 'геометрия', 'два\t слова', 'два  слова']), ['геометрия', 'два слова'])
  assert.deepEqual(normalizeTags(['😀'.repeat(30)]), ['😀'.repeat(30)])
  assert.throws(() => normalizeTags(['а'.repeat(31)]), /Тег должен быть не длиннее 30 символов/)
  const ten = Array.from({ length: 10 }, (_, index) => String(index))
  assert.deepEqual(normalizeTags([...ten, ...ten, '']), ten)
  assert.throws(() => normalizeTags([...ten, 'ещё']), /Можно указать не больше 10 тегов/)
})

test('POST библиотеки: текущие данные, image_id и is_test, без полей интерфейса', () => {
  for (const isTest of [false, true]) {
    const block = example()
    block.collapsed = true
    block.questions[0].uploading = true
    block.questions[0].options[0].editing = true
    block.questions[0].points = 2
    block.questions[0].options[0].is_correct = true
    block.questions[0].finish_rules = [{ key: 'r1', condition: { match_all: true, items: [{ question: 'q1', operator: 'answered' }] }, message: 'Конец' }]
    const body = libraryPayload(block, isTest, { title: ' Новое ', description: ' ', tags: [' ТЕГ ', 'тег'], is_public: true })
    assert.equal(body.title, 'Новое')
    assert.equal(body.description, null)
    assert.equal(body.is_test, isTest)
    assert.deepEqual(body.tags, ['тег'])
    assert.equal(body.block.questions[0].image_id, 7)
    assert.equal(body.block.questions[0].image, undefined)
    assert.equal(body.block.collapsed, undefined)
    assert.equal(body.block.questions[0].uploading, undefined)
    assert.equal(body.block.questions[0].options[0].editing, undefined)
    assert.equal('points' in body.block.questions[0], isTest)
    assert.equal('is_correct' in body.block.questions[0].options[0], isTest)
    assert.equal('condition' in body.block.questions[1], !isTest)
    assert.equal('finish_rules' in body.block.questions[0], !isTest)
    assert.equal(body.block.questions[2].options, undefined)
    assert.equal(block.questions[0].image.id, 7)
  }
})

test('Параметры списка: пустые фильтры отсутствуют, тег нормализован, тип и offset сохранены', () => {
  assert.deepEqual(libraryParams({ query: ' ', tag: '', scope: 'all', type: 'all' }), { limit: 20, offset: 0 })
  assert.deepEqual(libraryParams({ query: ' Поиск ', tag: ' ДВА  СЛОВА ', scope: 'public', type: 'test' }, 40),
    { limit: 20, offset: 40, query: 'Поиск', tag: 'два слова', scope: 'public', is_test: true })
  assert.equal(libraryParams({ type: 'test' }, 0, false).is_test, false)
  assert.equal(libraryParams({ type: 'survey' }).is_test, false)
  assert.equal(libraryParams({ scope: 'mine' }).scope, 'mine')
})


test('Подсказки тегов: пробелы, регистр, исключение выбранных и пустого поиска', () => {
  const rows = [{ name: 'геометрия', count: 3 }, { name: 'география', count: 2 }, { name: 'алгебра', count: 1 }]
  assert.deepEqual(filterTagSuggestions(rows, ['  ГЕОМЕТРИЯ  '], ' ГЕО '), [rows[1]])
  assert.deepEqual(filterTagSuggestions(rows, [], '  '), [])
  assert.deepEqual(filterTagSuggestions([{ name: '8 класс', count: 1 }], ['8   КЛАСС'], '8'), [])
  assert.deepEqual(normalizeTags([' География ', rows[1].name]), ['география'])
})

test('Пустая библиотека: поиск выше доступа, фиксированный тип не считается фильтром', () => {
  const expected = { all: 'В библиотеке пока нет блоков', mine: 'У вас пока нет своих блоков', public: 'Публичных блоков других составителей пока нет' }
  for (const [scope, message] of Object.entries(expected)) {
    const filters = { scope, query: ' ', tag: '', type: 'all' }
    assert.equal(libraryEmptyMessage(filters), message)
    for (const change of [{ query: 'нет' }, { tag: 'тег' }, { type: 'test' }]) {
      assert.equal(libraryEmptyMessage({ ...filters, ...change }), 'Ничего не найдено')
    }
    assert.equal(libraryEmptyMessage({ ...filters, type: 'test' }, true), message)
    assert.equal(libraryEmptyMessage(filters, false), message)
    assert.equal(libraryEmptyMessage({ ...filters, query: 'нет' }, false), 'Ничего не найдено')
  }
})


test('Просмотр блока: настройки, название, ключи и внутренние условия, изображение', () => {
  const item = { title: 'Название библиотеки', is_test: false, block: example() }
  item.block.questions[0].finish_rules = [{ key: 'r', message: 'Стоп' }]
  const original = structuredClone(item)
  const form = libraryPreviewForm(item)
  assert.equal(form.title, item.title)
  assert.equal(form.is_test, false)
  assert.equal(form.take_by_blocks, true)
  assert.equal(form.allow_free_navigation, true)
  assert.equal(form.completion_message, null)
  assert.equal(form.blocks.length, 1)
  assert.deepEqual(form.question_order, [1, 2, 3])
  assert.equal(form.blocks[0].id, 1)
  const [first, second] = form.blocks[0].questions
  assert.deepEqual(first.options, [{ id: 1, text: 'Да' }])
  assert.deepEqual(second.condition.items, [{ question_id: 1, operator: 'chosen', option_id: 1 }])
  assert.deepEqual(first.image, { id: 7, url: '/uploads/image.png' })
  assert.deepEqual(first.finish_rules, [])
  assert.deepEqual(visibleContent(form, {}).blocks[0].questions.map(q => q.id), [1, 3])
  assert.deepEqual(visibleContent(form, { 1: { option_ids: [1] } }).blocks[0].questions.map(q => q.id), [1, 2, 3])
  first.image.url = '/changed'
  assert.deepEqual(item, original)
})

test('Просмотр публичного тестового блока не содержит правильных ответов и баллов', () => {
  const item = { title: 'Чужой тест', is_test: true, is_public: true, block: example() }
  item.block.questions[0].points = 10
  item.block.questions[0].options[0].is_correct = true
  item.block.questions[1].correct_text_answers = ['Ответ']
  const form = libraryPreviewForm(item)
  assert.equal(form.is_test, true)
  for (const question of form.blocks[0].questions) {
    assert.equal('points' in question, false)
    assert.equal('correct_text_answers' in question, false)
    assert.ok(question.options.every(option => !('is_correct' in option)))
  }
  for (const field of ['time_limit_minutes', 'grading_scale', 'shuffle_questions', 'shuffle_answer_options']) {
    assert.equal(field in form, false)
  }
  assert.equal(item.block.questions[0].options[0].is_correct, true)
})

test('Просмотр блока только из info остаётся страницей без полей ответа', () => {
  const form = libraryPreviewForm({ title: 'Пояснение', is_test: false,
    block: { key: 'b', questions: [{ key: 'info', type: 'info', text: 'Инструкция', image: { id: 9, url: '/uploads/info.png' } }] } })
  const pages = attemptPages(form, visibleContent(form, {}).blocks)
  assert.equal(pages.length, 1)
  assert.equal(pages[0].questions[0].type, 'info')
  assert.equal(pages[0].numbered.size, 0)
  assert.deepEqual(pages[0].questions[0].image, { id: 9, url: '/uploads/info.png' })
})
