import test from 'node:test'
import assert from 'node:assert/strict'
import { needsEditConfirmation, listAccess, lockTransition, needsLockTimer, needsExitDialog, wasEditConfirmed, confirmEdit, inviteError, invitePath, localDate, lockConflict, setInviteNotice, takeInviteNotice, collaborationText as text } from './collaboration.js'
import { accessMessage } from './access.js'
import { formSavePayload, formSnapshot } from './formEditor.js'
test('Список: права владельца и соавтора, занятие, опубликованная форма', () => {
  const form={my_role:'coauthor',is_published:false,lock:{locked_by:{id:1,name:'Анна'},is_mine:false}}
  assert.deepEqual(listAccess(form),{other:true,canRelease:false,canDelete:false,canLeave:true,label:'Редактирует: Анна'})
  form.my_role='owner'; assert.equal(listAccess(form).canRelease,true);assert.equal(listAccess(form).canDelete,true)
  form.lock.is_mine=true; assert.equal(listAccess(form).label,'Занято вами');assert.equal(listAccess(form).other,false)
  form.is_published=true;assert.equal(listAccess(form).label,'');assert.equal(listAccess(form).other,false)
})
test('Занятие: состояния, таймер и окно выхода', () => {
  let state=lockTransition('idle','begin');assert.equal(state,'acquiring')
  assert.equal(needsLockTimer(state),false)
  assert.equal(lockTransition(state,'conflict'),'occupied')
  state=lockTransition(state,'success');assert.equal(state,'owned');assert.equal(needsExitDialog(state,false),true)
  state=lockTransition(state,'network');assert.equal(state,'offline');assert.equal(needsLockTimer(state),true)
  state=lockTransition(state,'conflict');assert.equal(state,'lost');assert.equal(needsLockTimer(state),false);assert.equal(needsExitDialog(state,false),false)
  state=lockTransition(state,'success');assert.equal(needsLockTimer(state),true);assert.equal(needsExitDialog(state,true),false)
  assert.equal(lockConflict({status:409,body:{locked_by:{id:1}}}),true)
  assert.equal(lockConflict({status:409,body:{detail:'Форма уже опубликована'}}),false)
})
test('Подтверждение отдельное для каждой формы и вкладки; хранилище может быть запрещено', () => {
  const map=new Map(), storage={getItem:key=>map.get(key),setItem:(key,value)=>map.set(key,value)}
  assert.equal(wasEditConfirmed(storage,1),false);confirmEdit(storage,1);assert.equal(wasEditConfirmed(storage,1),true)
  assert.equal(wasEditConfirmed(storage,2),false);assert.equal(wasEditConfirmed({getItem:()=>null},1),false)
  assert.doesNotThrow(()=>confirmEdit(null,1));assert.equal(wasEditConfirmed(null,1),false)
})
test('Приглашение: адрес, ошибки, права и одноразовое сообщение', () => {
  assert.equal(invitePath('a/b'),'/invite/a%2Fb')
  for (const [status,message] of [[404,text.invalid],[409,text.already],[401,text.login],[403,text.inviteDenied]]) assert.equal(inviteError({status}),message)
  for (const user of [{is_author:false},{is_admin:true}]) assert.equal(accessMessage(user,{inviteOnly:true}),text.inviteDenied)
  assert.equal(accessMessage({is_author:true},{inviteOnly:true}),'')
  assert.equal(accessMessage({is_author:true},{formManager:true}),'')
  setInviteNotice(true);assert.equal(takeInviteNotice(),text.accepted+'. '+text.published);assert.equal(takeInviteNotice(),'')
  assert.equal(localDate('2026-12-14T12:00:00').toISOString(),'2026-12-14T12:00:00.000Z')
})
test('Роль и занятие не отправляются в PUT и не влияют на несохранённые изменения', () => {
  const form={is_test:false,blocks:[],my_role:'owner',lock:{expires_at:'old'}}
  const snapshot=formSnapshot(form);form.lock.expires_at='new'
  assert.equal(formSnapshot(form),snapshot);assert.equal('my_role' in formSavePayload(form),false);assert.equal('lock' in formSavePayload(form),false)
})

test('Окно начала редактирования нужно только при наличии соавторов', () => {
  assert.equal(needsEditConfirmation({ owner: { id: 1 }, coauthors: [], invite: { code: 'pending' } }), false)
  assert.equal(needsEditConfirmation({ coauthors: [{ user_id: 2 }] }), true)
  assert.equal(needsEditConfirmation({ coauthors: [{ user_id: 2 }, { user_id: 3 }] }), true)
})
