export const collaborationText = {
  title: 'Соавторы формы', coauthors: 'Соавторы', coauthor: 'Соавтор',
  start: 'Пока вы редактируете, форма будет недоступна другим составителям, у которых к ней есть доступ. Продолжить?',
  startButton: 'Начать редактирование', list: 'К списку',
  exit: 'Вы закончили работу над формой? Если подтвердите, другие соавторы смогут её редактировать',
  release: 'Освободить форму', keep: 'Оставить за мной', stay: 'Остаться',
  force: name => `Составитель ${name} не закончил работу. Если освободить форму сейчас, его несохранённые изменения пропадут. Освободить?`,
  forceButton: 'Освободить принудительно',
  occupied: lock => `Сейчас форму редактирует ${lock?.locked_by?.name || 'другой пользователь'} (занято до ${localTime(lock?.expires_at)})`,
  lost: lock => `Форма занята другим: ${lock?.locked_by?.name || 'другой пользователь'}. Сохранение невозможно`,
  network: 'Нет связи, занятие может истечь',
  stale: 'Данные на экране могут быть старее сохранённых. Перезагрузите страницу, чтобы увидеть актуальную версию',
  reload: 'Загрузить актуальную версию', reloadConfirm: 'Несохранённые правки будут потеряны. Загрузить актуальную версию?',
  reacquire: 'Занять заново', leave: 'Покинуть форму', leaveConfirm: 'Покинуть форму? Доступ соавтора будет потерян.',
  remove: 'Убрать', removeConfirm: 'Убрать соавтора из формы?',
  create: 'Создать ссылку-приглашение', revoke: 'Отозвать ссылку', copy: 'Копировать', copied: 'Скопировано', close: 'Закрыть',
  inviteDenied: 'Приглашения доступны только составителям',
  invalid: 'Ссылка недействительна или истекла. Попросите владельца создать новую',
  already: 'Вы уже участвуете в этой форме', login: 'Войдите в аккаунт',
  accepted: 'Вы стали соавтором формы', published: 'Редактировать её нельзя, доступна статистика',
  accept: 'Принять', reject: 'Отклонить',
}
export function localDate(value) {
  if (!value) return null
  return new Date(/[zZ]|[+-]\d{2}:\d{2}$/.test(value) ? value : value + 'Z')
}
export function localTime(value) { return localDate(value)?.toLocaleTimeString('ru-RU', { hour: '2-digit', minute: '2-digit' }) || '—' }
export function lockConflict(error) { return error.status === 409 && !!error.body?.locked_by }
export function listAccess(form) {
  const other = !form.is_published && !!form.lock?.locked_by && !form.lock.is_mine
  return { other, canRelease: other && ['owner', 'admin'].includes(form.my_role),
    canDelete: form.my_role === 'owner', canLeave: form.my_role === 'coauthor',
    label: form.is_published || !form.lock?.locked_by ? '' : form.lock.is_mine ? 'Занято вами' : `Редактирует: ${form.lock.locked_by.name}` }
}
export function lockTransition(state, event) {
  if (event === 'begin') return 'acquiring'
  if (event === 'success') return 'owned'
  if (event === 'conflict') return ['owned', 'offline', 'lost'].includes(state) ? 'lost' : 'occupied'
  if (event === 'network') return ['owned', 'offline'].includes(state) ? 'offline' : 'error'
  return 'idle'
}
export const needsLockTimer = state => ['owned', 'offline'].includes(state)
export const needsExitDialog = (state, published) => !published && needsLockTimer(state)
const promptKey = id => `quiz_edit_confirmed_${id}`
export function wasEditConfirmed(storage, id) { try { return storage.getItem(promptKey(id)) === '1' } catch { return false } }
export function confirmEdit(storage, id) { try { storage.setItem(promptKey(id), '1') } catch { /* Вкладка без хранилища спросит снова. */ } }
export function inviteError(error) { return ({ 404: collaborationText.invalid, 409: collaborationText.already, 401: collaborationText.login, 403: collaborationText.inviteDenied })[error.status] || error.message }
export const invitePath = code => `/invite/${encodeURIComponent(code)}`
let notice = ''
export function setInviteNotice(published) { notice = collaborationText.accepted + (published ? '. ' + collaborationText.published : '') }
export function takeInviteNotice() { const result = notice; notice = ''; return result }

export function needsEditConfirmation({ coauthors }) { return coauthors.length > 0 }
