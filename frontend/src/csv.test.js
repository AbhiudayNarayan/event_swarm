import assert from 'node:assert/strict'
import { readFileSync } from 'node:fs'
import test from 'node:test'
import { toCsv } from './csv.js'
import { postLength } from './posts.js'

const PEOPLE = [
  ['name', 'email', 'role', 'team_name', 'college'],
  ['Rao, Priya', 'priya@example.com', 'mentor', 'A', ''],
  ['=1+1', 'one@example.com', 'participant', '@team', ''],
  ['Say "hi"', 'hi@example.com', 'judge', 'Two\nlines', ''],
  ['आशा वर्मा', 'asha@example.com', 'participant', '', ''],
]

test('the server test reads exactly what this page writes', () => {
  const saved = readFileSync(new URL('../../backend/tests/data/people_from_browser.csv', import.meta.url), 'utf8')
  assert.equal(toCsv(PEOPLE), saved)
})

test('numbers stay numbers, text that looks like a formula does not run', () => {
  assert.equal(toCsv([[-5, '-5', null]]), "-5,'-5,\r\n")
})

test('X counts links as 23 and emoji as 2', () => {
  assert.equal(postLength('twitter', 'Hi https://example.com/a/very/long/address 🎉'), 3 + 23 + 1 + 2)
  assert.equal(postLength('linkedin', 'abc'), 3)
})
