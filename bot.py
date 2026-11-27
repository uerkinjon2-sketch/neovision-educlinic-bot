import os, sqlite3, csv, io
from telegram import Update, InlineKeyboardButton as B, InlineKeyboardMarkup as K
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, filters, ContextTypes
TOKEN=os.environ['BOT_TOKEN']; ADMIN=int(os.environ['ADMIN_ID'])
db=sqlite3.connect(os.getenv('DB_PATH','neo.db'))
db.execute('CREATE TABLE IF NOT EXISTS agents(id INTEGER PRIMARY KEY,name TEXT,school TEXT,approved INTEGER DEFAULT 0)')
db.execute('CREATE TABLE IF NOT EXISTS leads(id INTEGER PRIMARY KEY,agent INTEGER,name TEXT,phone TEXT,status TEXT DEFAULT "new")'); db.commit()
def menu(): return K([[B('Maktab maslahatchisi',callback_data='agent')],[B('Ota-ona / konsultatsiya',callback_data='parent')],[B('EDU CLINIC haqida',callback_data='info')]])
async def start(u,c):
 c.user_data.clear(); ref=0
 if c.args and c.args[0].startswith('a_'):
  try: ref=int(c.args[0][2:])
  except ValueError: pass
 if db.execute('SELECT 1 FROM agents WHERE id=? AND approved=1',(ref,)).fetchone(): c.user_data['ref']=ref
 await u.message.reply_text('NEO VISION | EDU CLINIC\nHar bir bola — alohida salohiyat.',reply_markup=menu())
async def click(u,c):
 q=u.callback_query; await q.answer(); uid=q.from_user.id; d=q.data
 if d=='info': await q.message.reply_text('EDU CLINIC: qobiliyatlarni o‘rganish, akademik, kasbiy va hayotiy kompetensiyalar, individual roadmap va mentorlik. Xizmatlar pilot bosqichida.',reply_markup=menu())
 elif d=='agent':
  a=db.execute('SELECT approved FROM agents WHERE id=?',(uid,)).fetchone()
  if a:
   if a[0]:
    n=db.execute('SELECT count(*) FROM leads WHERE agent=?',(uid,)).fetchone()[0]; bot=await c.bot.get_me(); await q.message.reply_text(f'Havolangiz: https://t.me/{bot.username}?start=a_{uid}\nArizalar: {n}')
   else: await q.message.reply_text('Tasdiqlash kutilmoqda.')
  else: c.user_data['step']='aname'; await q.message.reply_text('Ism va familiyangiz?')
 elif d=='parent': await q.message.reply_text('Rozilik: ism va telefoningiz NEO VISION konsultatsiyasi uchun saqlanadi va administratorga beriladi. Maslahatchi faqat umumiy arizalar sonini ko‘radi. /delete orqali o‘chirishni so‘rashingiz mumkin.',reply_markup=K([[B('Roziman',callback_data='consent')],[B('Bekor qilish',callback_data='cancel')]]))
 elif d=='consent': c.user_data['step']='pname'; await q.message.reply_text('Ota-ona ismi?')
 elif d=='cancel': c.user_data.clear(); await q.message.reply_text('Bekor qilindi.',reply_markup=menu())
 elif d.startswith('approve_') and uid==ADMIN:
  aid=int(d.split('_')[1]); db.execute('UPDATE agents SET approved=1 WHERE id=?',(aid,)); db.commit(); await q.message.reply_text('Tasdiqlandi.'); await c.bot.send_message(aid,'Hamkorligingiz tasdiqlandi. /start orqali havolangizni oling.')
async def msg(u,c):
 s=c.user_data.get('step'); t=u.message.text.strip(); uid=u.effective_user.id
 if not t or len(t)>150: await u.message.reply_text('150 belgidan oshmagan javob kiriting.'); return
 if s=='aname': c.user_data['name']=t; c.user_data['step']='school'; await u.message.reply_text('Maktab raqami va hududi?')
 elif s=='school':
  db.execute('INSERT OR IGNORE INTO agents VALUES(?,?,?,0)',(uid,c.user_data['name'],t)); db.commit(); c.user_data.pop('step',None); await u.message.reply_text('Ariza qabul qilindi.'); await c.bot.send_message(ADMIN,f'Yangi maslahatchi: {c.user_data["name"]}\nMaktab: {t}',reply_markup=K([[B('Tasdiqlash',callback_data=f'approve_{uid}')]]))
 elif s=='pname': c.user_data['name']=t; c.user_data['step']='phone'; await u.message.reply_text('Telefon raqamingiz (+998...)?')
 elif s=='phone':
  import re
  if not re.fullmatch(r'\+?[0-9 ()-]{9,20}',t): await u.message.reply_text('Telefon raqamini tekshiring.'); return
  db.execute('INSERT INTO leads VALUES(?,?,?,?,"new") ON CONFLICT(id) DO UPDATE SET name=excluded.name,phone=excluded.phone',(uid,c.user_data.get('ref',0),c.user_data['name'],t)); db.commit(); c.user_data.pop('step',None); await u.message.reply_text('Arizangiz qabul qilindi. Administrator bog‘lanadi.'); await c.bot.send_message(ADMIN,f'Yangi konsultatsiya: {c.user_data["name"]}\nTelefon: {t}\nID: {uid}')
 else: await u.message.reply_text('/start orqali menyuni oching.')
async def export(u,c):
 if u.effective_user.id!=ADMIN:return
 f=io.StringIO(); w=csv.writer(f); w.writerow(['id','agent','name','phone','status']); w.writerows([["'"+str(v) if str(v).startswith(('=','+','-','@')) else v for v in row] for row in db.execute('SELECT * FROM leads')]); await u.message.reply_document(io.BytesIO(f.getvalue().encode('utf-8-sig')),filename='leads.csv')
async def status(u,c):
 if u.effective_user.id!=ADMIN:return
 if len(c.args)!=2 or not c.args[0].isdigit() or c.args[1] not in ['new','contacted','booked','paid','closed']: await u.message.reply_text('/status ID new|contacted|booked|paid|closed'); return
 db.execute('UPDATE leads SET status=? WHERE id=?',(c.args[1],int(c.args[0]))); db.commit(); await u.message.reply_text('Holat yangilandi.')
async def delete(u,c):
 uid=u.effective_user.id; db.execute('DELETE FROM leads WHERE id=?',(uid,)); db.execute('UPDATE leads SET agent=0 WHERE agent=?',(uid,)); db.execute('DELETE FROM agents WHERE id=?',(uid,)); db.commit(); c.user_data.clear(); await u.message.reply_text('Bot bazasidagi yozuvlaringiz o‘chirildi. Administratorga yuborilgan xabarlar uchun alohida murojaat qiling.'); await c.bot.send_message(ADMIN,f'{uid} ma’lumotlarini o‘chirish so‘rovi: xabarlar va eksportlarni ham tekshiring.')
app=Application.builder().token(TOKEN).build()
for cmd,fn in [('start',start),('export',export),('status',status),('delete',delete)]: app.add_handler(CommandHandler(cmd,fn))
app.add_handler(CallbackQueryHandler(click)); app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,msg)); app.run_polling()
