import { expect, test } from '@playwright/test'

const demoCourseCode = 'DEMO-CELL-101'
const demoCourseName = 'DEMO - Cell Biology'

async function signIn(page: import('@playwright/test').Page, role: 'admin' | 'student') {
  await page.goto('/login')
  await page.getByLabel('Email address').fill(role === 'admin' ? 'admin@demo.com' : 'student@demo.com')
  await page.getByLabel('Password').fill(role === 'admin' ? 'Admin123!' : 'Student123!')
  await page.getByRole('button', { name: 'Sign in' }).click()
}

test('admin manages courses and syllabus end to end', async ({ page }) => {
  const courseCode = `PW-${Date.now()}`
  let courseName = 'Playwright Course'
  await signIn(page, 'admin')
  await page.getByRole('link', { name: 'Courses' }).click()
  await expect(page.getByRole('heading', { name: 'Course management' })).toBeVisible()

  await page.getByLabel('Course name').fill(courseName)
  await page.getByLabel('Course code').fill(courseCode)
  await page.getByLabel('Description').fill('End-to-end course description')
  await page.getByRole('button', { name: 'Create course' }).click()
  await expect(page.getByText('Course created')).toBeVisible()

  await page.getByLabel('Search courses').fill(courseCode)
  await page.getByRole('button', { name: 'Search' }).click()
  await expect(page.getByText(courseCode)).toBeVisible()
  await page.getByRole('button', { name: 'Clear' }).click()

  const row = page.getByRole('row').filter({ hasText: courseCode })
  await row.getByRole('button', { name: 'Edit' }).click()
  await page.getByLabel('Course name').fill(`${courseName} Updated`)
  await page.getByRole('button', { name: 'Save course' }).click()
  courseName = `${courseName} Updated`
  await expect(page.getByText('Course updated', { exact: true })).toBeVisible()
  await row.getByRole('button', { name: 'Edit' }).click()
  await page.getByRole('button', { name: 'Cancel edit' }).click()

  const syllabusFile = { name: 'syllabus.txt', mimeType: 'text/plain', buffer: Buffer.from('Week one: Foundations') }
  await row.getByLabel(`Syllabus file for ${courseName}`).setInputFiles(syllabusFile)
  await row.getByRole('button', { name: 'Upload syllabus' }).click()
  await expect(page.getByText('Syllabus uploaded')).toBeVisible()
  await row.getByRole('button', { name: 'Read' }).click()
  await expect(page.getByText('Week one: Foundations')).toBeVisible()
  await row.getByRole('button', { name: 'Close syllabus' }).click()

  await row.getByLabel(`Syllabus file for ${courseName}`).setInputFiles({
    name: 'replacement.txt', mimeType: 'text/plain', buffer: Buffer.from('Week two: Applications'),
  })
  await row.getByRole('button', { name: 'Replace syllabus' }).click()
  await expect(page.getByText('Syllabus uploaded')).toBeVisible()
  page.once('dialog', dialog => dialog.accept())
  await row.getByRole('button', { name: 'Delete syllabus' }).click()
  await expect(page.getByText('Syllabus deleted')).toBeVisible()

  page.once('dialog', dialog => dialog.accept())
  await row.getByRole('button', { name: 'Delete', exact: true }).click()
  await expect(page.getByText('Course deleted')).toBeVisible()
})

test('student joins and leaves courses, manages groups, and groups own files', async ({ page }) => {
  await signIn(page, 'student')
  await page.getByRole('link', { name: 'Courses' }).click()
  await page.getByLabel('Search courses').fill(demoCourseCode)
  await page.getByRole('button', { name: 'Search' }).click()
  await expect(page.getByRole('heading', { name: demoCourseName })).toBeVisible()
  const courseCard = page.locator('.course-card').filter({ hasText: demoCourseCode })
  await expect(courseCard.getByRole('button', { name: 'Leave course' })).toBeVisible()
  await courseCard.getByRole('button', { name: 'Leave course' }).click()
  await expect(page.getByText(`Left ${demoCourseName}`)).toBeVisible()
  await courseCard.getByRole('button', { name: 'Join course' }).click()
  await expect(page.getByText(`Joined ${demoCourseName}`)).toBeVisible()
  await courseCard.getByRole('button', { name: 'Read syllabus' }).click()
  await expect(page.getByText(/DEMO SYLLABUS - Cell Biology/)).toBeVisible()
  await courseCard.getByRole('button', { name: 'Close syllabus' }).click()
  await courseCard.getByRole('button', { name: 'Leave course' }).click()
  await expect(page.getByText(`Left ${demoCourseName}`)).toBeVisible()
  await courseCard.getByRole('button', { name: 'Join course' }).click()
  await expect(page.getByText(`Joined ${demoCourseName}`)).toBeVisible()
  await page.getByRole('button', { name: 'Clear' }).click()

  await page.getByRole('link', { name: 'Learning groups' }).click()
  const groupName = `Playwright Private Group ${Date.now()}`
  const renamedGroupName = `${groupName} Renamed`
  const notesTitle = `playwright-notes-${Date.now()}`
  await page.getByLabel('Group name').fill(groupName)
  await page.getByRole('button', { name: 'Create group' }).click()
  await expect(page.getByText('Group created')).toBeVisible()
  const groupRow = page.locator('.group-row').filter({ hasText: groupName })
  page.once('dialog', dialog => dialog.accept(renamedGroupName))
  await groupRow.getByRole('button', { name: 'Rename' }).click()
  await expect(page.getByText('Group renamed')).toBeVisible()

  await page.getByRole('link', { name: 'Study materials' }).click()
  await page.locator('input[type="file"]').setInputFiles({
    name: `${notesTitle}.txt`, mimeType: 'text/plain', buffer: Buffer.from('Private group material'),
  })
  await expect(page.getByText('Material uploaded successfully')).toBeVisible()
  const uploadedRow = page.getByRole('row').filter({ hasText: notesTitle })
  const renamedNotesTitle = `${notesTitle} renamed`
  page.once('dialog', dialog => dialog.accept(renamedNotesTitle))
  await uploadedRow.getByRole('button', { name: 'Rename' }).click()
  await expect(page.getByText('Material renamed')).toBeVisible()
  const materialRow = page.getByRole('row').filter({ hasText: renamedNotesTitle })
  await materialRow.getByLabel(`Group for ${renamedNotesTitle}`).selectOption({ label: renamedGroupName })
  await materialRow.getByRole('button', { name: 'Move' }).click()
  await expect(page.getByText('File group updated')).toBeVisible()
  await page.getByLabel('Filter files by group').selectOption({ label: renamedGroupName })
  await expect(page.getByText(renamedNotesTitle, { exact: true })).toBeVisible()

  await page.getByRole('link', { name: 'Learning groups' }).click()
  const renamedRow = page.locator('.group-row').filter({ hasText: renamedGroupName })
  page.once('dialog', dialog => dialog.accept())
  await renamedRow.getByRole('button', { name: 'Delete' }).click()
  await expect(page.getByText('Group deleted; its files are now ungrouped')).toBeVisible()
  await page.getByRole('link', { name: 'Study materials' }).click()
  await page.getByLabel('Filter files by group').selectOption('ungrouped')
  await expect(page.getByText(renamedNotesTitle, { exact: true })).toBeVisible()
  page.once('dialog', dialog => dialog.accept())
  await materialRow.getByRole('button', { name: 'Delete', exact: true }).click()
  await expect(page.getByText('Material deleted')).toBeVisible()
})

test('student can open their quiz and flashcard workspace', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Email address').fill('student@demo.com')
  await page.getByLabel('Password').fill('Student123!')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByRole('link', { name: 'Quizzes & flashcards' }).click()
  await expect(page.getByRole('heading', { name: 'Quizzes & flashcards' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Create a quiz' })).toBeVisible()
  await expect(page.getByRole('heading', { name: 'Create flashcards' })).toBeVisible()
})

test('admin is redirected away from the student learning workspace', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Email address').fill('admin@demo.com')
  await page.getByLabel('Password').fill('Admin123!')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'System dashboard' })).toBeVisible()
  await page.goto('/learning')
  await expect(page).toHaveURL(/\/admin$/)
  await expect(page.getByRole('heading', { name: 'System dashboard' })).toBeVisible()
  await page.goto('/personal')
  await expect(page).toHaveURL(/\/admin$/)
})

test('quiz and flashcard controls submit, explain, flip, and delete', async ({ page }) => {
  await page.route('**/api/files/**', route => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify([{ id: 77, title: 'E2E biology notes' }]),
  }))
  await page.route('**/api/learning/**', async route => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    if (request.method() === 'GET' && path.endsWith('/quizzes/attempts')) {
      return route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
    }
    if (request.method() === 'GET' && path.endsWith('/flashcards')) {
      return route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
    }
    if (request.method() === 'POST' && path.endsWith('/quizzes')) {
      return route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: JSON.stringify({
          id: 12, title: 'Cell structure quiz', topic: 'Cells', difficulty: 'medium',
          questions: [{ id: 6, prompt: 'What controls what enters a cell?', options: [{ id: 'a', text: 'Membrane' }, { id: 'b', text: 'Ribosome' }] }],
        }),
      })
    }
    if (request.method() === 'POST' && path.endsWith('/quizzes/12/submit')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          id: 12, score: 0, correct_count: 0, total: 1,
          results: [{ question_id: 6, prompt: 'What controls what enters a cell?', selected_option_id: 'b', correct_option_id: 'a', correct_answer: 'Membrane', explanation: 'The membrane regulates entry.', is_correct: false }],
        }),
      })
    }
    if (request.method() === 'POST' && path.endsWith('/questions/6/explain')) {
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ explanation: 'The membrane is the selective boundary.' }) })
    }
    if (request.method() === 'POST' && path.endsWith('/flashcards')) {
      return route.fulfill({
        status: 201,
        contentType: 'application/json',
        body: JSON.stringify({ id: 31, title: 'Cell cards', source_file_id: 77, cards: [{ id: 55, front: 'What is diffusion?', back: 'Movement from high to low concentration.' }] }),
      })
    }
    if (request.method() === 'DELETE' && path.endsWith('/flashcards/31')) {
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ message: 'Flashcard deck deleted' }) })
    }
    return route.fulfill({ status: 404, contentType: 'application/json', body: JSON.stringify({ detail: 'Unexpected test request' }) })
  })
  await page.goto('/login')
  await page.getByLabel('Email address').fill('student@demo.com')
  await page.getByLabel('Password').fill('Student123!')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: /Good to see you/ })).toBeVisible()
  await page.getByRole('link', { name: 'Quizzes & flashcards' }).click()

  const fileSelectors = page.getByLabel('Study file')
  await fileSelectors.nth(0).selectOption('77')
  await page.getByLabel('Topic', { exact: true }).fill('Cells')
  await page.getByRole('button', { name: 'Generate quiz' }).click()
  await expect(page.getByText('What controls what enters a cell?')).toBeVisible()
  await page.getByLabel('Ribosome').check()
  await page.getByRole('button', { name: 'Submit quiz' }).click()
  await expect(page.getByText('Score: 0% (0/1)')).toBeVisible()
  await page.getByRole('button', { name: 'Explain my mistake' }).click()
  await expect(page.getByText('The membrane is the selective boundary.')).toBeVisible()

  await fileSelectors.nth(1).selectOption('77')
  await page.getByRole('button', { name: 'Generate flashcards' }).click()
  await page.getByRole('button', { name: /What is diffusion/ }).click()
  await expect(page.getByText('Movement from high to low concentration.')).toBeVisible()
  page.once('dialog', dialog => dialog.accept())
  await page.getByRole('button', { name: 'Delete deck' }).click()
  await expect(page.getByText('No flashcard decks yet.')).toBeVisible()
})

test('student can open their saved study chat', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Email address').fill('student@demo.com')
  await page.getByLabel('Password').fill('Student123!')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await page.getByRole('link', { name: 'Study chat' }).click()
  await expect(page.getByRole('heading', { name: 'Study chat' })).toBeVisible()
  await page.getByRole('button', { name: 'New chat' }).click()
  await expect(page.getByRole('heading', { name: 'New conversation' })).toBeVisible()
  page.once('dialog', dialog => dialog.accept('E2E conversation'))
  await page.getByRole('button', { name: 'Rename New conversation' }).click()
  await expect(page.getByRole('heading', { name: 'E2E conversation' })).toBeVisible()
  page.once('dialog', dialog => dialog.accept())
  await page.getByRole('button', { name: 'Delete E2E conversation' }).click()
  await expect(page.getByRole('heading', { name: 'No conversation selected' })).toBeVisible()
})

test('admin is redirected away from student conversations', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Email address').fill('admin@demo.com')
  await page.getByLabel('Password').fill('Admin123!')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'System dashboard' })).toBeVisible()
  await page.goto('/chat')
  await expect(page).toHaveURL(/\/admin$/)
})

test('chat displays a saved assistant answer with its source page', async ({ page }) => {
  await page.route('**/api/chat/**', async route => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    if (request.method() === 'GET' && path.endsWith('/conversations')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify([{ id: 91, title: 'E2E cited chat', updated_at: '2026-12-25T12:00:00Z' }]),
      })
    }
    if (request.method() === 'GET' && path.endsWith('/conversations/91/messages')) {
      return route.fulfill({ status: 200, contentType: 'application/json', body: '[]' })
    }
    if (request.method() === 'POST' && path.endsWith('/conversations/91/messages')) {
      return route.fulfill({
        status: 200,
        contentType: 'application/json',
        body: JSON.stringify({
          user_message: { id: 101, role: 'user', content: 'What stores DNA?', sources: [], created_at: '2026-12-25T12:01:00Z' },
          assistant_message: {
            id: 102,
            role: 'assistant',
            content: 'DNA is stored in the nucleus.',
            sources: [{ source_type: 'file', source_id: 'file:77', title: 'Cell notes.pdf', page_number: 3 }],
            created_at: '2026-12-25T12:01:01Z',
          },
        }),
      })
    }
    return route.fulfill({ status: 404, contentType: 'application/json', body: JSON.stringify({ detail: 'Unexpected test request' }) })
  })
  await page.goto('/login')
  await page.getByLabel('Email address').fill('student@demo.com')
  await page.getByLabel('Password').fill('Student123!')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: /Good to see you/ })).toBeVisible()
  await page.getByRole('link', { name: 'Study chat' }).click()
  await page.getByLabel('Your question').fill('What stores DNA?')
  await page.getByRole('button', { name: 'Send message' }).click()
  await expect(page.getByText('DNA is stored in the nucleus.')).toBeVisible()
  await expect(page.getByText(/Cell notes\.pdf · page 3/)).toBeVisible()
})

test('analysis and planning controls create, edit, complete, and delete owned items', async ({ page }) => {
  let timetable: Array<{ id: number; day_of_week: number; start_time: string; duration_minutes: number; topic: string }> = []
  let exams: Array<{ id: number; title: string; exam_date: string }> = []
  let reminders: Array<{
    id: number
    attempt_id: number
    topic: string
    interval_days: number
    due_at: string
    completed_at: string | null
    is_due: boolean
  }> = [{
    id: 33, attempt_id: 12, topic: 'Cell biology', interval_days: 1,
    due_at: '2026-12-26T09:00:00Z', completed_at: null, is_due: false,
  }]
  await page.route('**/api/personal/**', async route => {
    const request = route.request()
    const path = new URL(request.url()).pathname
    if (request.method() === 'GET' && path.endsWith('/analysis')) {
      return route.fulfill({
        status: 200, contentType: 'application/json',
        body: JSON.stringify({ total_attempts: 2, overall_accuracy: 55, topics: [{ topic: 'Cell biology', attempts: 2, question_count: 10, correct_count: 5, accuracy: 50, classification: 'weak' }] }),
      })
    }
    if (request.method() === 'GET' && path.endsWith('/recommendations')) {
      return route.fulfill({
        status: 200, contentType: 'application/json',
        body: JSON.stringify([{ topic: 'Cell biology', title: 'Cell biology lessons', url: 'https://www.khanacademy.org/science/biology', provider: 'Khan Academy' }]),
      })
    }
    if (request.method() === 'GET' && path.endsWith('/roadmap')) {
      return route.fulfill({
        status: 200, contentType: 'application/json',
        body: JSON.stringify([{ id: 'cells', topic: 'Cell biology', priority: 'medium', accuracy: 50, suggestion: 'Review cell structures using your quiz results.', source_attempt_ids: [12] }]),
      })
    }
    if (request.method() === 'GET' && path.endsWith('/timetable')) return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(timetable) })
    if (request.method() === 'GET' && path.endsWith('/exams')) return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(exams) })
    if (request.method() === 'GET' && path.endsWith('/reminders')) return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(reminders) })
    if (request.method() === 'POST' && path.endsWith('/timetable')) {
      timetable = [{ id: 20, ...request.postDataJSON() }]
      return route.fulfill({ status: 201, contentType: 'application/json', body: JSON.stringify(timetable[0]) })
    }
    if (request.method() === 'PATCH' && path.endsWith('/timetable/20')) {
      timetable = timetable.map(item => ({ ...item, ...request.postDataJSON() }))
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify(timetable[0]) })
    }
    if (request.method() === 'DELETE' && path.endsWith('/timetable/20')) {
      timetable = []
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ message: 'Study session deleted' }) })
    }
    if (request.method() === 'POST' && path.endsWith('/exams')) {
      exams = [{ id: 21, ...request.postDataJSON() }]
      return route.fulfill({ status: 201, contentType: 'application/json', body: JSON.stringify(exams[0]) })
    }
    if (request.method() === 'DELETE' && path.endsWith('/exams/21')) {
      exams = []
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ message: 'Exam removed' }) })
    }
    if (request.method() === 'POST' && path.endsWith('/reminders/33/complete')) {
      reminders = reminders.map(item => ({ ...item, completed_at: '2026-12-25T10:00:00Z' }))
      return route.fulfill({ status: 200, contentType: 'application/json', body: JSON.stringify({ message: 'Reminder completed' }) })
    }
    return route.fulfill({ status: 404, contentType: 'application/json', body: JSON.stringify({ detail: 'Unexpected test request' }) })
  })
  await page.goto('/login')
  await page.getByLabel('Email address').fill('student@demo.com')
  await page.getByLabel('Password').fill('Student123!')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: /Good to see you/ })).toBeVisible()
  await page.getByRole('link', { name: 'Analysis & planning' }).click()
  await expect(page.getByRole('heading', { name: 'Analysis & planning' })).toBeVisible()
  await expect(page.getByRole('link', { name: 'Cell biology lessons' })).toHaveAttribute('href', 'https://www.khanacademy.org/science/biology')

  await page.getByLabel('Topic').fill('Cell biology')
  await page.getByLabel('Day').selectOption('4')
  await page.getByRole('button', { name: 'Add study session' }).click()
  await expect(page.getByText(/Thursday · 09:00/)).toBeVisible()
  await page.getByRole('button', { name: 'Edit' }).click()
  await page.getByLabel('Topic').fill('Cell review')
  await page.getByRole('button', { name: 'Save changes' }).click()
  await expect(page.getByText(/Cell review · 30 minutes/)).toBeVisible()
  await page.getByRole('button', { name: 'Edit' }).click()
  await page.getByRole('button', { name: 'Cancel edit' }).click()
  page.once('dialog', dialog => dialog.accept())
  await page.getByRole('button', { name: 'Delete' }).click()
  await expect(page.getByText('No study sessions scheduled.')).toBeVisible()

  await page.getByLabel('Exam name').fill('Biology final')
  await page.getByLabel('Exam date').fill('2099-01-01')
  await page.getByRole('button', { name: 'Add exam' }).click()
  await expect(page.getByText('Biology final')).toBeVisible()
  page.once('dialog', dialog => dialog.accept())
  await page.getByRole('button', { name: 'Delete' }).click()
  await expect(page.getByText('No exams added yet.')).toBeVisible()

  await page.getByRole('button', { name: 'Mark reviewed' }).click()
  await expect(page.getByText('Completed', { exact: true })).toBeVisible()
})

test('progress charts, badges, activity and PDF report use the progress API', async ({ page }) => {
  await page.route('**/api/progress**', async route => {
    const path = new URL(route.request().url()).pathname
    if (path.endsWith('/report.pdf')) {
      return route.fulfill({ status: 200, contentType: 'application/pdf', body: '%PDF-1.4\n% test report' })
    }
    if (path.endsWith('/activity')) {
      return route.fulfill({
        status: 200, contentType: 'application/json',
        body: JSON.stringify([{ id: 8, event_type: 'quiz_submitted', detail: 'Submitted Biology quiz', created_at: '2026-12-25T12:00:00Z' }]),
      })
    }
    return route.fulfill({
      status: 200, contentType: 'application/json',
      body: JSON.stringify({
        total_attempts: 1, overall_accuracy: 100, current_streak: 1,
        quiz_scores: [{ attempt_id: 90, topic: 'Biology', score: 100, submitted_at: '2026-12-25T12:00:00Z' }],
        daily_activity: [{ date: '2026-12-25', count: 3 }],
        badges: [{ id: 'first-quiz', title: 'First quiz', description: 'Completed your first quiz.' }],
      }),
    })
  })
  await page.goto('/login')
  await page.getByLabel('Email address').fill('student@demo.com')
  await page.getByLabel('Password').fill('Student123!')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: /Good to see you/ })).toBeVisible()
  await page.getByRole('link', { name: 'Progress & badges' }).click()
  await expect(page.getByRole('heading', { name: 'Progress & badges' })).toBeVisible()
  await expect(page.getByText('First quiz', { exact: true })).toBeVisible()
  await expect(page.getByText('Submitted Biology quiz')).toBeVisible()
  const downloadPromise = page.waitForEvent('download')
  await page.getByRole('button', { name: 'Download PDF report' }).click()
  const download = await downloadPromise
  expect(download.suggestedFilename()).toBe('agentic-lms-progress.pdf')
})

test('admin analytics stays aggregate-only and dark mode persists across routes', async ({ page }) => {
  await page.route('**/api/admin/analytics', route => route.fulfill({
    status: 200,
    contentType: 'application/json',
    body: JSON.stringify({
      total_students: 4, active_students: 3, total_courses: 2,
      enrollments: 5, total_files: 7, submitted_quizzes: 6, average_score: 81.5,
    }),
  }))
  await page.goto('/login')
  await page.getByLabel('Email address').fill('admin@demo.com')
  await page.getByLabel('Password').fill('Admin123!')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: 'System dashboard' })).toBeVisible()
  await page.getByRole('link', { name: 'Analytics' }).click()
  await expect(page.getByRole('heading', { name: 'System analytics' })).toBeVisible()
  await expect(page.getByText('81.5%')).toBeVisible()
  await expect(page.getByText(/No student-specific activity/)).toBeVisible()

  await page.getByRole('button', { name: 'Toggle dark mode' }).first().click()
  await expect(page.locator('.app-shell')).toHaveClass(/dark/)
  await page.getByRole('link', { name: 'Courses' }).click()
  await expect(page.locator('.app-shell')).toHaveClass(/dark/)
  await page.reload()
  await expect(page.locator('.app-shell')).toHaveClass(/dark/)
})

test('student settings toggle updates persistent dark mode', async ({ page }) => {
  await page.goto('/login')
  await page.getByLabel('Email address').fill('student@demo.com')
  await page.getByLabel('Password').fill('Student123!')
  await page.getByRole('button', { name: 'Sign in' }).click()
  await expect(page.getByRole('heading', { name: /Good to see you/ })).toBeVisible()
  await page.getByRole('link', { name: 'Settings' }).click()
  await page.locator('.settings-card').getByRole('button', { name: 'Toggle dark mode' }).click()
  await expect(page.locator('.app-shell')).toHaveClass(/dark/)
  await page.reload()
  await expect(page.locator('.app-shell')).toHaveClass(/dark/)
  await page.locator('.settings-card').getByRole('button', { name: 'Toggle dark mode' }).click()
  await expect(page.locator('.app-shell')).not.toHaveClass(/dark/)
})
