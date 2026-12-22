"""lastz-agent: automatizacion de Last Z via puente Lua inyectado (Frida).

Uso:
  python -u lastz_agent.py install    # (re)instala el listener en el juego
  python -u lastz_agent.py test       # verifica conexion
  python -u lastz_agent.py status     # donaciones, correo pendiente, ciencia
  python -u lastz_agent.py helpall    # Ayudar a todos (alianza)
  python -u lastz_agent.py watch [s]  # vigilante: ayuda+radar auto cada N seg (def 60)
  python -u lastz_agent.py donate     # dona a tecnologia de alianza (todas las disponibles)
  python -u lastz_agent.py mail       # pide lista de correo y reclama recompensas pendientes
  python -u lastz_agent.py radar      # reclama recompensas de eventos de radar terminados
  python -u lastz_agent.py chat [room] [n]   # lee ultimos n msgs (rooms: alliance, r4r5)
  python -u lastz_agent.py say [room] <txt>  # envia al chat (def alliance)
  python -u lastz_agent.py chatbot [--auto]  # vigila alliance+r4r5, sugiere o responde
  python -u lastz_agent.py news [--msg]      # feed oficial de noticias (codes incl.)
  python -u lastz_agent.py announce <txt>    # publica en el tablon Anuncio (R4+)
  python -u lastz_agent.py vote "pregunta" "opt1;opt2" [horas]  # votacion nativa
  python -u lastz_agent.py exec "..." # ejecuta Lua arbitrario en el juego
  python -u lastz_agent.py do "..."   # LLM genera+ejecuta Lua (usa game_api.md)
  python -u lastz_agent.py serve      # sesion interactiva (lua por stdin)

Transporte: archivo %TEMP%\\lastz_bot_cmd.lua -> ejecuta en UpdateBeat -> %TEMP%\\lastz_bot_out.txt
Requiere: juego abierto (Survival.exe), agent.js compilado en ../il2cpp_tools/.
"""
import sys, os, threading, time
import frida
try:
    import db as _db
except Exception:
    _db = None

_here = os.path.dirname(os.path.abspath(__file__))
FROZEN = getattr(sys, 'frozen', False)
# En exe (PyInstaller): BASE_DIR = carpeta del exe — ahi viven los
# archivos editables por el usuario (config.json, game_knowledge.md).
# BUNDLE_DIR = _MEIPASS con los datos empaquetados de solo-lectura.
BASE_DIR = os.path.dirname(sys.executable) if FROZEN else _here
BUNDLE_DIR = getattr(sys, '_MEIPASS', _here) if FROZEN else _here


def _data_file(*parts):
    """Ruta a un archivo de datos: primero junto al exe/script (editable),
    si no existe cae al bundle de PyInstaller."""
    p = os.path.join(BASE_DIR, *parts)
    if os.path.exists(p):
        return p
    return os.path.join(BUNDLE_DIR, *parts)


AGENT_JS = _data_file('agent', 'agent.js')
if not os.path.exists(AGENT_JS):  # fallback al workspace de desarrollo
    AGENT_JS = os.path.join(_here, '..', '..', 'il2cpp_tools', 'agent.js')
# ranking/ = datos del bot (vs/, presencia_log, historial) — junto al exe
# en frozen, en la raiz del repo en desarrollo
_RANK_DIR = os.path.join(BASE_DIR if FROZEN else os.path.join(_here, '..'),
                         'ranking')
GAME_PROC = 'Survival.exe'
CMD_FILE = os.path.join(os.environ['TEMP'], 'lastz_bot_cmd_v10.lua')

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

# ---- snippets Lua ----
LUA_STATUS = r"""
local mdm = DataCenter.MailDataManager
local sci = DataCenter.AllianceScienceDataManager
local pend = 0
local n = 0
for uid,m in pairs(mdm.mailList or {}) do
  n = n + 1
  if m.rewardStatus == 0 then pend = pend + 1 end
end
return string.format('donaciones_restantes=%s/%s | mails=%d pend_reward=%d | recommend=%s',
  tostring(sci.useNum), tostring(sci.maxNum), n, pend, tostring(sci.recommendId))
"""

# Ayuda de alianza: dispara OnHelpAll (handler real del boton "ayudar a todos")
# y ademas recorre otherHelpInfoList enviando AllianceRenderHelp por helpId
# (VERIFICADO — vacia la lista). AlHelpAll solo no basta para todos los tipos.
LUA_HELPALL = r"""
local m = DataCenter.AllianceHelpDataManager
local mt = getmetatable(m).__index
local r1 = 'btnErr'
local ok1,e1 = pcall(mt.OnHelpAll, m)
r1 = tostring(ok1)..'/'..tostring(e1)
local ids = {}
for k,e in pairs(m.otherHelpInfoList or {}) do
  ids[#ids+1] = e.helpId
end
local ok2,e2 = pcall(function()
  for _,hid in ipairs(ids) do
    SFSNetwork.SendMessage(MsgDefines.AllianceRenderHelp, hid)
  end
end)
return 'boton='..r1..' por_id='..#ids..' sent='..tostring(ok2)..' helpNum='..tostring(m.helpNum)
"""

# Dona una carga por ciclo: primero las gratis (useNum), luego con oro
# (al.science.donate.gold — capturado por sniffer; args extra de la UI son
# posiciones de animacion y se omiten). El tope diario en diamantes viene
# de config.json donate_gold_cap (goldNum=coste por donacion, tipicamente
# 4 -> 500 dia = 125 donaciones). Contador real: maxGoldNum-useGoldNum.
LUA_DONATE_ONE = r"""
local sci = DataCenter.AllianceScienceDataManager
local gold_cap = GOLD_CAP_PLACEHOLDER
local t = (sci.alScienceList or {})[sci.recommendId] or {}
local pct = tonumber(t.needPro) and tonumber(t.needPro) > 0
  and math.floor(tonumber(t.currentPro or 0) / tonumber(t.needPro) * 100) or 0
if sci.useNum > 0 then
  SFSNetwork.SendMessage(MsgDefines.AlScienceDonate, sci.recommendId)
  return string.format('donada tech=%s (%d%%) restantes=%s',
    tostring(sci.recommendId), pct, tostring(sci.useNum))
end
-- gratis agotadas: con oro hasta el tope diario
-- useGoldNum cuenta DONACIONES (999999999->...); diamantes = count*goldNum
local coste = tonumber(t.goldNum) or 4
local usadas = tonumber(sci.maxGoldNum) - tonumber(sci.useGoldNum)
local gastado = usadas * coste
if gold_cap <= 0 or gastado + coste > gold_cap then
  return string.format('agotado (oro hoy=%d/%d)', gastado, gold_cap)
end
SFSNetwork.SendMessage('al.science.donate.gold', sci.recommendId)
return string.format('donada-oro tech=%s (%d%%) oro=%d/%d',
  tostring(sci.recommendId), pct, gastado + coste, gold_cap)
"""

# Ciclo de claims CONSOLIDADO — un solo exec devuelve 'k=v;k=v'.
# Misma logica que los bloques sueltos (verificados); Python imprime
# solo los cambios notables. ~7 round-trips -> 1 por ciclo.
LUA_WATCH_CLAIMS = r"""
local out = {}
local function emit(k,v) out[#out+1] = k..'='..tostring(v) end
-- 1. ayuda a aliados
local hm = DataCenter.AllianceHelpDataManager
local hmt = getmetatable(hm).__index
pcall(hmt.OnHelpAll, hm)
-- wire real del boton 'manito' (capturado por sniffer): un solo mensaje
-- ayuda a TODOS los pendientes con timestamp como watermark
pcall(SFSNetwork.SendMessage, 'al.help.all', os.time() * 1000)
local ids = {}
for k,e in pairs(hm.otherHelpInfoList or {}) do
  local hid = e.helpId
  if hid and not (_G.__helped_ids or {})[tostring(hid)] then
    _G.__helped_ids = _G.__helped_ids or {}
    _G.__helped_ids[tostring(hid)] = true
    ids[#ids+1] = hid
  end
end
for _,hid in ipairs(ids) do
  pcall(SFSNetwork.SendMessage, MsgDefines.AllianceRenderHelp, hid)
end
emit('help', #ids)
emit('helpNum', hm.helpNum)
emit('acc', DataCenter.AllianceShopDataManager.accPoint)
-- 1b. identidad: alianza + jugador (para el dashboard — dinamico,
--     funciona en cualquier alianza/servidor)
local okA, ab = pcall(function() return DataCenter.AllianceBaseDataManager.allianceBaseData end)
if okA and type(ab) == 'table' then
  emit('ally', string.format('%s|%s|%s/%s|%s',
    tostring(ab.allianceName or '?'), tostring(ab.abbr or '?'),
    tostring(ab.curMember or '?'), tostring(ab.maxMember or '?'),
    tostring(ab.leaderName or '?')))
end
local p = LuaEntry.Player
if p then
  -- armyPower = solo tropas; el poder del ranking esta en el member
  local pw = p.armyPower or 0
  pcall(function()
    for uid, m in pairs(
        DataCenter.AllianceMemberDataManager.allianceMembers or {}) do
      if m.name == p.name and tonumber(m.power) then
        pw = tonumber(m.power) break
      end
    end
  end)
  emit('me', string.format('%s|%s|%s', tostring(p.name or '?'),
    tostring(p.serverId or '?'), tostring(pw)))
  -- volcado de campos *power* del Player para identificar el del HQ
  -- (armyPower=solo tropas; el total ~112M esta en otro campo)
  pcall(function()
    local parts = {}
    for _, src in ipairs({p, p.data, p.playerData, p.baseData}) do
      if type(src) == 'table' then
        for k, v in pairs(src) do
          if type(v) == 'number' and type(k) == 'string'
              and k:lower():find('power') then
            parts[#parts + 1] = string.format('%s=%d', k, v)
          end
        end
      end
    end
    if #parts > 0 then emit('pwf', table.concat(parts, ',')) end
  end)
end
-- 2. donacion tech (gratis -> oro con tope)
local sci = DataCenter.AllianceScienceDataManager
local gold_cap = GOLD_CAP_PLACEHOLDER
local t = (sci.alScienceList or {})[sci.recommendId] or {}
local pct = tonumber(t.needPro) and tonumber(t.needPro) > 0
  and math.floor(tonumber(t.currentPro or 0) / tonumber(t.needPro) * 100) or 0
if (tonumber(sci.useNum) or 0) > 0 then
  -- vacia TODOS los usos disponibles (1 send por uso — verificado 10->9)
  local nd = 0
  for i = 1, tonumber(sci.useNum) do
    pcall(SFSNetwork.SendMessage, MsgDefines.AlScienceDonate, sci.recommendId)
    nd = nd + 1
  end
  emit('donate', string.format('donada x%d tech=%s (%d%%) rest=%s',
    nd, tostring(sci.recommendId), pct, tostring(sci.useNum)))
else
  -- sin usos: countdown a la proxima recarga (timePoint=ultima + 18m)
  local tp = tonumber(sci.timePoint) or 0
  local bl = tonumber(sci.refreshTimeBlock) or 0
  emit('dnext', math.floor((tp + bl - os.time() * 1000) / 1000))
  local coste = tonumber(t.goldNum) or 4
  local usadas = tonumber(sci.maxGoldNum) - tonumber(sci.useGoldNum)
  local gastado = usadas * coste
  if gold_cap > 0 and gastado + coste <= gold_cap then
    SFSNetwork.SendMessage('al.science.donate.gold', sci.recommendId)
    emit('donate', string.format('donada-oro tech=%s (%d%%) oro=%d/%d',
      tostring(sci.recommendId), pct, gastado + coste, gold_cap))
  end
end
emit('tech', sci.recommendId)
-- 3. radar: reclama terminados + ayudas (type=19)
-- RADAR_SAVE: en dias de guardado (jue->vie, dom->lun del VS) los FINISHED
-- no se reclaman — los puntos del claim cuentan en el tema del dia VS.
local save_radar = RADAR_SAVE_PLACEHOLDER
local rm = DataCenter.RadarCenterDataManager
local etm = DataCenter.DetectEventTemplateManager
local uuids = {}
local ayudas = 0
local finished = 0
for k,e in pairs(rm.events or {}) do
  if e.state == 1 then
    finished = finished + 1
    if not save_radar then uuids[#uuids+1] = e.uuid end
  elseif tonumber(e.state) == 0 then
    -- eventos de ayuda a aliado: la UI envia help.start + help.end con
    -- el uuid del evento (capturado por sniffer). type=19 = ayuda.
    local t = etm:GetDetectEventTemplate(tonumber(e.eventId) or 0)
    if t and tonumber(t.type) == 19 then
      pcall(SFSNetwork.SendMessage, 'detect.event.help.start', e.uuid)
      pcall(SFSNetwork.SendMessage, 'detect.event.help.end', e.uuid)
      ayudas = ayudas + 1
    end
  end
end
if #uuids > 0 then
  pcall(SFSNetwork.SendMessage, MsgDefines.BatchDetectEventRewardReceive, uuids)
end
emit('radar', #uuids)
emit('radarsaved', save_radar and finished or 0)
emit('radarhelp', ayudas)
-- 4. correo: solo si hay no-leidos (gate barato)
local f = DataCenter.MailFacade
local gm = f._groupManager
local gmt = getmetatable(gm).__index
local un = 0
for gid = 1, 18 do
  local ok, g = pcall(gmt.GetGroup, gm, gid)
  if ok and g then un = un + (tonumber(g.unreadCount) or 0) end
end
if un > 0 then
  local rmm = f._rewardManager
  local rmt = getmetatable(rmm).__index
  pcall(rmt.SetAllReward, rmm, true)
  local done = 0
  for gid = 1, 18 do
    if pcall(rmt.ReadAndRewardGroup, rmm, gid) then done = done + 1 end
  end
  emit('mail', 'unread='..un..' grupos='..done)
end
-- 5. regalos alianza — la lista es LAZY: hay que pedirla (alliance.reward.list)
--    o el claim-all itera una lista vacia y no cobra nada. giftNum es
--    contador parcial hasta que se hace fetch.
local gm2 = DataCenter.AllianceGiftDataManager
pcall(SFSNetwork.SendMessage, MsgDefines.AllianceGiftList)
local gn = 0
for _, g in pairs(gm2.giftInfoList or {}) do
  if tonumber(g.receiveState) == 0 then gn = gn + 1 end
end
if gn > 0 then
  pcall(SFSNetwork.SendMessage, MsgDefines.AllianceReceiveAllGift)
end
emit('gift', gn)
-- 5b. skills de efecto de heroe (combustible/energia/recursos) — la burbuja
--     del edificio envia use.hero.effect.skill; m:Use() arma los args solo.
--     num>0 = cantidad reclamable; num=0 = buff ya activo (server lo ignora)
local hes = DataCenter.HeroEffectSkillManager
local fx = 0
for id, d in pairs(hes.dataDict or {}) do
  if hes:CanUse(id) and (tonumber(d.num) or 0) > 0 then
    pcall(function() hes:Use(id) end)
    fx = fx + 1
  end
end
emit('fxskill', fx)
-- 5c. tareas diarias — el boton "Reclamar todo" REAL manda
--     DailyQuestGetAllReward (receive.daily.task.and.stage.reward),
--     capturado con sniffer. Gate: DailyTaskManager.dailyQuestTasks
--     state==1 = reclamable. (ReceiveOneTask del TaskManager NO sirve:
--     solo muta la lista cliente, el server nunca recibe el claim)
local dt = DataCenter.DailyTaskManager
local tpend = 0
for k,t in pairs(dt.dailyQuestTasks or {}) do
  if tonumber(t.state or t.questState or -1) == 1 then tpend = tpend + 1 end
end
if tpend > 0 then
  pcall(SFSNetwork.SendMessage, MsgDefines.DailyQuestGetAllReward)
end
emit('tasks', tpend)
-- 5d. recursos de la base — IsHaveResource es el gate real del juego
-- (burbujas sobre edificios); UseNewResBatchCollect VERIFICADO. Cadencia
-- horaria: las burbujas se llenan por produccion, no tiene sentido antes.
local bmr = DataCenter.BuildManager
local okH, hasRes = pcall(function() return bmr:IsHaveResource() end)
if okH and hasRes and RES_GATE_PLACEHOLDER then
  pcall(function() bmr:UseNewResBatchCollect() end)
  emit('res', 1)
end
-- 5e. recompensas de RECOLECCION (marchas gather terminadas) — capturado
-- con sniffer: gather.collect.reward <array-lua de uuids>. La lista vive
-- en CollectRewardDataManager.collectRewardList (uuid->obj).
local gu = {}
for u,_ in pairs(DataCenter.CollectRewardDataManager.collectRewardList or {}) do
  gu[#gu+1] = u
end
if #gu > 0 then
  pcall(SFSNetwork.SendMessage, 'gather.collect.reward', gu)
end
emit('gather', #gu)
-- 6. ataques entrantes — RadarAlarmDataManager.IsMarchInMyAlarm es la
--    MISMA logica con la que el juego pinta las alertas rojas del radar.
--    Dedup en _G.__alarm_sent (uuid->true): detalle solo la 1a vez.
if ALERTS_PLACEHOLDER then
  local ram = DataCenter.RadarAlarmDataManager
  local wm = DataCenter.WorldMarchDataManager
  _G.__alarm_sent = _G.__alarm_sent or {}
  local inc, newd = 0, {}
  for _, m in pairs(wm.allMarches or {}) do
    local okA, isMine = pcall(function() return ram:IsMarchInMyAlarm(m) end)
    if okA and isMine then
      inc = inc + 1
      local uk = tostring(m.uuid)
      if not _G.__alarm_sent[uk] then
        _G.__alarm_sent[uk] = true
        local eta = math.floor(((tonumber(m.endTime) or 0) - os.time()*1000) / 1000)
        newd[#newd+1] = string.format('%s|%s|%d',
          tostring(m.ownerName or '?'), tostring(m.allianceAbbr or '?'), eta)
      end
    end
  end
  emit('incoming', inc)
  if #newd > 0 then emit('inc', table.concat(newd, ',')) end
end
-- 7. marcha automatica a eventos de radar type=21/22 (ver game_api §5.1):
--    state=0 + type marchable + formacion libre + no enviada ya. Dedup
--    por uuid de EVENTO (_G.__march_sent) — el evento persiste state=0
--    hasta que la marcha llega, sin dedup reenviariamos cada ciclo.
if MARCH_PLACEHOLDER and _G.__march_send then
  local afd = DataCenter.ArmyFormationDataManager
  local wmym = DataCenter.WorldMyMarchDataManager
  _G.__march_sent = _G.__march_sent or {}
  local marchok, marchwait = 0, 0
  for k,e in pairs(rm.events or {}) do
    if tonumber(e.state) == 0 and not _G.__march_sent[tostring(e.uuid)] then
      local t = etm:GetDetectEventTemplate(tonumber(e.eventId) or 0)
      local ty = t and tonumber(t.type) or -1
      local tgt = ty == 21 and 2 or (ty == 22 and 47 or nil)
      if tgt then
        -- ya hay marcha mia hacia ese punto? (relog dedup)
        local ya = false
        for _, mm in pairs(wmym.allMarches or {}) do
          if tostring(mm.targetPos) == tostring(e.pointId) then ya = true break end
        end
        if not ya then
          local fid
          for i = 1, 3 do
            local fi = afd:GetOneArmyInfoByIndex(i)
            if fi and tonumber(fi.state) == 0 then fid = fi.uuid break end
          end
          if fid then
            _G.__march_sent[tostring(e.uuid)] = true
            _G.__march_send(fid, e.pointId, tgt,
              ty == 22 and e.relatedUuid or 0)
            marchok = marchok + 1
          else
            marchwait = marchwait + 1
          end
        end
      end
    end
  end
  emit('marchok', marchok)
  emit('marchwait', marchwait)
end
-- 8. puntos VS del dia (Alliance Duel): mi score + totales de equipo.
--    Sirve para cerrar el loop: el bot sabe si sus acciones sumaron.
--    Solo emitir si la lista esta poblada (nm>0): tras relogin/reinicio
--    myAllianceDailyRank llega vacia y emitir 0 pisaba el marcador real.
local acd = DataCenter.AllianceCompeteDataManager
if acd then
  local myUid = tostring(LuaEntry.Player.uid)
  local me, mine, foe, nm = 0, 0, 0, 0
  for _, p in pairs(acd.myAllianceDailyRank or {}) do
    nm = nm + 1
    local s = tonumber(p.score) or 0
    mine = mine + s
    if tostring(p.uid) == myUid then me = s end
  end
  for _, p in pairs(acd.enemyAllianceDailyRank or {}) do
    foe = foe + (tonumber(p.score) or 0)
  end
  if nm > 0 then
    emit('vsme', me)
    emit('vsteam', mine)
    emit('vsfoe', foe)
  end
end
-- NOTA: el cierre de popups NO va aqui — los sends son async y el
-- modal (UICommonRewardPopUp) lo abre la respuesta del server, que
-- llega despues de este exec. El watch corre LUA_DISMISS_REWARD al
-- final de cada tick, cuando las ventanas ya existen.
return table.concat(out, ';')
"""

# Speedups de cola — formato capturado por sniffer al pulsar "acelerar":
#   queue.ccd.m.new {isGold=0, qUUID=<uuid>, itemIDs='<id>;<n>'}
# El server RECHAZA en silencio items de type2 incorrecto (probado:
# type2=3 sobre cola de hospital = sin efecto, item intacto). El type2
# del template marca la categoria: curas=4 (familia 200240-246).
# Greedy grande->chico cubriendo el tiempo restante; <90s no se gasta.
LUA_SU_FN = r"""
_G.__su_apply = function(q, t2)
  local tm = DataCenter.ItemTemplateManager
  local inv = {}
  for k,v in pairs(DataCenter.ItemData.ItemInfos or {}) do
    if type(v)=='table' and v.itemId then
      local t = tm:GetItemTemplate(tonumber(v.itemId) or 0)
      if t and tonumber(t.type2) == t2 then
        local n = tonumber(v.count) or 0
        local val,u = tostring(t.para1 or ''):match('(%d+);(%a)')
        local sec = (tonumber(val) or 0) * ({s=1,m=60,h=3600,d=86400})[u or 's']
        if n > 0 and sec > 0 then
          inv[#inv+1] = {id=tonumber(v.itemId), n=n, sec=sec}
        end
      end
    end
  end
  table.sort(inv, function(a,b) return a.sec > b.sec end)
  local rem = (tonumber(q.endTime) or 0) - math.floor(os.time()*1000)
  local used = 0
  for _,it in ipairs(inv) do
    if rem <= 90000 then break end
    local n = math.min(it.n, math.floor(rem/1000/it.sec))
    if n > 0 then
      pcall(SFSNetwork.SendMessage, 'queue.ccd.m.new',
            {isGold=0, qUUID=q.uuid, itemIDs=tostring(it.id)..';'..n})
      rem = rem - n*it.sec*1000
      used = used + n
    end
  end
  -- si queda un resto chico que el item menor cubre, cerrar la cola
  if rem > 0 and rem <= 90000 then
    local sm = inv[#inv]
    if sm and rem <= sm.sec*1000 and sm.n > 0 then
      pcall(SFSNetwork.SendMessage, 'queue.ccd.m.new',
            {isGold=0, qUUID=q.uuid, itemIDs=tostring(sm.id)..';1'})
      used = used + 1
    end
  end
  return used
end
-- dedup por uuid->endTime: el server rebaja endTime tras CADA item, asi
-- que re-aplicamos cuando el estado avanza (hasta rem<=90s o sin items).
-- Marcar solo uuid bloqueaba la cola para siempre tras la 1ra pasada.
_G.__su_sent = _G.__su_sent or {}
_G.__su_fresh = function(q)
  return _G.__su_sent[tostring(q.uuid)] ~= tonumber(q.endTime)
end
_G.__su_mark = function(q)
  _G.__su_sent[tostring(q.uuid)] = tonumber(q.endTime)
end
"""

# Barrido de colas — RED DE SEGURIDAD cada 4 ticks (~60s); el camino normal
# lo cubren los hooks de push (LUA_HOOK_QUEUES, reaccion ~0s). Esto cubre:
# colas ya terminadas ANTES del login (no emiten push), y ayudas cuyo
# SendCallHelp el server rechazo (uuid ya marcado en __help_sent).
LUA_WATCH_QUEUES = LUA_SU_FN + r"""
_G.__su_plan = SU_PLAN_PLACEHOLDER   -- global: los hooks lo leen fresco
local out = {}
local function emit(k,v) out[#out+1] = k..'='..tostring(v) end
local qd = DataCenter.QueueDataManager
local hlp = DataCenter.AllianceHelpDataManager
local hlpt = getmetatable(hlp).__index
local okQ, allQ = pcall(function() return qd:GetAllQueue() end)
local cobradas, pedidas, hosp_fin, spdup = 0, 0, false, 0
if okQ and allQ then
  for _,q in pairs(allQ) do
    local real = q.uuid and q.funcUuid and tonumber(q.funcUuid) ~= 0
    if real then
      local ended = q.IsEnd and q:IsEnd()
      if ended then
        pcall(SFSNetwork.SendMessage, 'queue.finish', {uuid=q.uuid})
        cobradas = cobradas + 1
        if tonumber(q.type) == 3 then hosp_fin = true end
      elseif tonumber(q.state) == 2 then
        if tonumber(q.isHelped) == 0 then
          pcall(hlpt.SendCallHelp, hlp, q.uuid, 1, q.itemId)
          pedidas = pedidas + 1
        end
        -- speedups por tipo de cola segun el dia VS (SU_PLAN) — el server
        -- ignora en silencio type2 que no aplica, asi que el plan trae
        -- familias candidatas y solo la correcta consume items.
        local t2s = _G.__su_plan[tonumber(q.type)] or _G.__su_plan['*']
        if t2s and _G.__su_fresh(q) then
          _G.__su_mark(q)
          for _,t2 in ipairs(t2s) do
            spdup = spdup + _G.__su_apply(q, t2)
          end
        end
      end
    end
  end
end
emit('fin', cobradas)
emit('help', pedidas)
emit('spdup', spdup)
-- hospital: encola lote si hay heridos y ningun army curando.
-- Si acabamos de cobrar la cola (hosp_fin) 'heal' aun trae los valores
-- del lote cobrado — el server los resetea async; se cura igual.
local hosp = DataCenter.HospitalManager
if hosp:IsHaveInjuredSolider() then
  local arr, total = {}, 0
  local batch = {[107207]=100, [107107]=32, [107007]=42}
  for id,h in pairs(hosp.allHospital or {}) do
    local d = tonumber(h.dead) or 0
    if d > 0 and (hosp_fin or (tonumber(h.heal) or 0) == 0) then
      local n = math.min(d, batch[tonumber(id)] or 50)
      arr[tonumber(id)] = n
      total = total + n
    end
  end
  if total > 0 then
    pcall(SFSNetwork.SendMessage, 'hospital.cure', {arr=arr, gold=0})
    emit('cure', total)
  end
end
return table.concat(out, ';')
"""

# Snapshot VS por jugador: ranking diario de AMBAS alianzas compactado
# 'M|n=s;n=s||F|n=s;n=s'. Lo llama el watch con throttle (no en cada tick)
LUA_VS_DUMP = r"""
local acd = DataCenter.AllianceCompeteDataManager
if not acd then return '' end
local function pack(lst)
  local a = {}
  for _, p in pairs(lst or {}) do
    local nm = tostring(p.name or '?'):gsub('[;=|]', ' ')
    a[#a+1] = nm..'='..tostring(tonumber(p.score) or 0)
  end
  return table.concat(a, ';')
end
return 'M|'..pack(acd.myAllianceDailyRank)..'||F|'..pack(acd.enemyAllianceDailyRank)
"""

# Hooks EVENT-DRIVEN sobre los push de colas (reaccion ~0s, cero polling):
#   push.queue.update -> QueueFinishHandle: cobra + encola lote hospital
#   push.queue.add    -> UpdateQueueData: pide ayuda en colas nuevas
# Dedup por uuid en _G: la cola sigue IsEnd/unhelped hasta que el server
# procesa — sin dedup reenviariamos el mismo mensaje en cada push.
# Idempotente: siempre refresca __queue_onchange (los wrappers la buscan
# en _G en cada llamada); envuelve los metodos solo la primera vez.
LUA_HOOK_QUEUES = LUA_SU_FN + r"""
_G.__su_plan = _G.__su_plan or SU_PLAN_PLACEHOLDER  -- watch lo refresca
-- sniffer persistente: sobrevive reinstalaciones de hooks; solo se
-- instala si falta (el juego nuevo borra _G). Log corto + dump profundo
-- con patron configurable en _G.__sniff_pat.
if not _G.__sniff_log then
  _G.__sniff_log = {}
  _G.__sniff_pat = _G.__sniff_pat or 'march|formation'
  _G.__march_dump4 = ''
  local orig = SFSNetwork.SendMessage
  _G.__sniff_orig = orig
  -- dump con cap de 120 nodos por arg + depth 5: sin cap, un patron
  -- amplio congela el juego recorriendo tablas gigantes
  local function deep(x,d,b)
    if d<=0 or type(x)~='table' then return tostring(x):sub(1,22) end
    if x.ToLuaTable then
      local ok,t = pcall(function() return x:ToLuaTable() end)
      if ok then x = t end
    end
    local s=''
    for k,v in pairs(x) do
      if b.n>120 then return s..' ...CUT' end
      b.n=b.n+1
      s=s..' '..tostring(k)..'='
      if type(v)=='table' then s=s..'{'..deep(v,d-1,b)..'}'
      else s=s..tostring(v):sub(1,22) end
    end
    return s
  end
  SFSNetwork.SendMessage = function(md, ...)
    local a = {...}
    pcall(function()
      local line='1:'..tostring(md)
      for i,v in ipairs(a) do
        line=line..' '..(i+1)..':'..tostring(v):sub(1,120)
      end
      local L=_G.__sniff_log
      L[#L+1]=line
      if #L>60 then table.remove(L,1) end
      if tostring(md):match(_G.__sniff_pat or '') then
        local b={n=0}
        local o=tostring(md)..' |'
        for i,v in ipairs(a) do
          b.n=0
          o=o..i..':{'..deep(v,5,b)..'} '
        end
        _G.__march_dump4 = (_G.__march_dump4 or '')..'\n'..o
      end
    end)
    return orig(md, ...)
  end
end
-- __march_send: marcha a un punto del mundo con el formato REAL capturado
-- por deep-dump del sniffer (dic-2026). Wire EXACTO del juego:
--   world.march.formation.new <fid> <target> <targetUid>
--     '<src>;<dst>' 0 <nil> true <formationParam:SFSObject> 789 -1 false -1 false 0
-- formationParam REAL: {uuid=fuuid, power=N, heroInfos=[{heroUuid,index}] de
-- ESTA formacion, formations={armyId=count} = SOLDADOS (no holders!).
-- arg6 va NIL — el sniffer lo muestra ausente (salta de arg5 a arg7).
_G.__march_send = function(fid, dstPoint, target, targetUid)
  local ok0, err0 = pcall(function()
    local afd = DataCenter.ArmyFormationDataManager
    local fi = nil
    for i = 1, 3 do
      local x = afd:GetOneArmyInfoByIndex(i)
      if x and tostring(x.uuid) == tostring(fid) then fi = x break end
    end
    if not fi then print('[MARCH] formacion no hallada') return end
    local nh = 0
    for _ in pairs(fi.heroes or {}) do nh = nh + 1 end
    local harr = SFSArray.New()
    for hu, idx in pairs(fi.heroes or {}) do
      local ho = SFSObject.New()
      ho:PutLong('heroUuid', hu)
      ho:PutInt('index', tonumber(idx) or 0)
      harr:AddSFSObject(ho)
    end
    local fp = SFSObject.New()
    fp:PutLong('uuid', fid)
    fp:PutLong('power', tonumber(FormationUtil.GetFormationPowerByUuid(fid)) or 0)
    fp:PutSFSArray('heroInfos', harr)
    -- formations = ARRAY de objetos {armyId,count} (soldados) — NO mapa:
    -- dump real: formations={1={armyId=107107|count=2354}}
    local sold = SFSArray.New()
    for aid, cnt in pairs(fi.soldiers or {}) do
      local so = SFSObject.New()
      so:PutInt('armyId', tonumber(aid) or 0)
      so:PutInt('count', tonumber(cnt) or 0)
      sold:AddSFSObject(so)
    end
    fp:PutSFSArray('formations', sold)
    pcall(SFSNetwork.SendMessage, 'world.march.formation.new',
      fid, target, targetUid,
      tostring(LuaEntry.Player.world_main_pos)..';'..tostring(dstPoint),
      0, nh, true, fp, 789, -1, false, -1, false, 0)
    print('[MARCH] enviada fid='..tostring(fid)..' -> '..tostring(dstPoint))
  end)
  if not ok0 then print('[MARCH] error: '..tostring(err0)) end
end
local qdt = getmetatable(DataCenter.QueueDataManager).__index
_G.__fin_sent = _G.__fin_sent or {}
_G.__help_sent = _G.__help_sent or {}
_G.__queue_onchange = function()
  if _G.__qhook_busy then return end          -- reentrancia: SendCallHelp
  _G.__qhook_busy = true                       -- puede disparar otro push
  local ok, err = pcall(function()
    local qd = DataCenter.QueueDataManager     -- fresco: el manager puede
    local hlp = DataCenter.AllianceHelpDataManager  -- recrearse en relogin
    local hlpt = getmetatable(hlp).__index
    local allQ = qd:GetAllQueue()
    local hosp_fin = false
    for _,q in pairs(allQ or {}) do
      local real = q.uuid and q.funcUuid and tonumber(q.funcUuid) ~= 0
      if real then
        local uk = tostring(q.uuid)
        if q.IsEnd and q:IsEnd() then
          if not _G.__fin_sent[uk] then
            _G.__fin_sent[uk] = true
            pcall(SFSNetwork.SendMessage, 'queue.finish', {uuid=q.uuid})
            if tonumber(q.type) == 3 then hosp_fin = true end
            print('[EVQ] cola '..tostring(q.type)..' fin -> queue.finish')
          end
        elseif tonumber(q.state) == 2 then
          -- reintento cada 60s mientras isHelped==0: el primer send puede
          -- caer antes de que el server marque la cola como ayudable, y
          -- el dedup booleano la dejaba huérfana para siempre
          local lasth = _G.__help_sent[uk]
          if type(lasth) ~= 'number' then lasth = 0 end  -- v1 era booleano
          if tonumber(q.isHelped) == 0
             and os.time() - lasth >= 60 then
            _G.__help_sent[uk] = os.time()
            pcall(hlpt.SendCallHelp, hlp, q.uuid, 1, q.itemId)
            print('[EVQ] ayuda pedida cola '..tostring(q.type))
          end
          local t2s = (_G.__su_plan or {})[tonumber(q.type)]
                    or (_G.__su_plan or {})['*']
          if t2s and _G.__su_fresh(q) then
            _G.__su_mark(q)
            local nsu = 0
            for _,t2 in ipairs(t2s) do nsu = nsu + _G.__su_apply(q, t2) end
            if nsu > 0 then
              print('[EVQ] speedups cola '..tostring(q.type)..': '..nsu..' items')
            end
          end
        end
      end
    end
    if hosp_fin or os.time() >= (_G.__hosp_next or 0) then
      _G.__hosp_next = os.time() + 30   -- throttle: cualquier push revisa
      local hosp = DataCenter.HospitalManager  -- heridos, no solo fin hospital
      if hosp:IsHaveInjuredSolider() then
        local arr, total = {}, 0
        local batch = {[107207]=100, [107107]=32, [107007]=42}
        for id,h in pairs(hosp.allHospital or {}) do
          local d = tonumber(h.dead) or 0
          if d > 0 then
            local n = math.min(d, batch[tonumber(id)] or 50)
            arr[tonumber(id)] = n
            total = total + n
          end
        end
        if total > 0 then
          pcall(SFSNetwork.SendMessage, 'hospital.cure', {arr=arr, gold=0})
          print('[EVQ] hospital: curando='..total)
        end
      end
    end
  end)
  _G.__qhook_busy = false
  if not ok then print('[EVQ] err '..tostring(err)) end
end
-- ayuda instantanea por evento: los push de ayuda llaman UpdateHelpInfoList
-- que puebla otherHelpInfoList; el wrapper responde con RenderHelp en <1s.
-- El cap de puntos (1000/dia) solo frena MIS puntos — la ayuda al aliado
-- sigue acelerando su cola. Dedup propio: el manager marca handled pero
-- no siempre quita la entrada de la lista en el mismo push.
if not _G.__hhook_v2 then
  _G.__helped_ids = _G.__helped_ids or {}
  local hhm = getmetatable(DataCenter.AllianceHelpDataManager).__index
  if type(hhm.UpdateHelpInfoList) == 'function' then
    _G.__hhook_v2 = true
    local oh = hhm.UpdateHelpInfoList
    hhm.UpdateHelpInfoList = function(self, ...)
      local r = oh(self, ...)
      pcall(function()
        local hm = DataCenter.AllianceHelpDataManager
        local ht = getmetatable(hm).__index
        local n = 0
        for k,e in pairs(hm.otherHelpInfoList or {}) do
          local hid = e.helpId
          if hid and not _G.__helped_ids[tostring(hid)] then
            _G.__helped_ids[tostring(hid)] = true
            pcall(SFSNetwork.SendMessage, MsgDefines.AllianceRenderHelp, hid)
            n = n + 1
          end
        end
        if n > 0 then
          pcall(ht.OnHelpAll, hm)
          pcall(SFSNetwork.SendMessage, 'al.help.all', os.time() * 1000)
          print('[EVH] ayudas instantaneas='..n)
        end
      end)
      return r
    end
  end
end
-- boss hunt: DESACTIVADO (el usuario lo quito — el find devolvia bosses
-- muertos y las marchas eran no-op). __bosshook ya no se instala.
if _G.__qhook_v1 then return 'logica actualizada' end
_G.__qhook_v1 = true
if type(qdt.QueueFinishHandle) == 'function' then
  local ofin = qdt.QueueFinishHandle
  qdt.QueueFinishHandle = function(self, ...)
    local r = ofin(self, ...)
    pcall(_G.__queue_onchange)
    return r
  end
end
if type(qdt.UpdateQueueData) == 'function' then
  local oupd = qdt.UpdateQueueData
  qdt.UpdateQueueData = function(self, ...)
    local r = oupd(self, ...)
    pcall(_G.__queue_onchange)
    return r
  end
end
return 'hooks colas ON'
"""

LUA_MAIL_FETCH = "SFSNetwork.SendMessage(MsgDefines.MailGetMutiV4, 0, 50, '0') return 'lista pedida'"

# Reclama todo el correo: el mailList plano es legacy (vacio). El sistema V4
# agrupa por MailInternalGroup (1-18). El boton "reclamar todo" real hace
# SetAllReward(true) + ReadAndRewardGroup(gid) por grupo — QueryRewardable
# interno arma los uids y SendRewardBatch los reclama.
# Correo: gate barato = unreadCount por grupo (18 lecturas de campo).
# Solo si hay no-leidos corre el scan pesado de rewardStatus (~700 mails)
# y las llamadas ReadAndRewardGroup — antes corrian cada 45s = lag spike.
LUA_MAIL_CLAIM = r"""
local f = DataCenter.MailFacade
local gm = f._groupManager
local gmt = getmetatable(gm).__index
local un = 0
for gid = 1, 18 do
  local ok, g = pcall(gmt.GetGroup, gm, gid)
  if ok and g then un = un + (tonumber(g.unreadCount) or 0) end
end
if un <= 0 then return 'pend=0' end
local rm = f._rewardManager
local rmt = getmetatable(rm).__index
local pend = 0
for gid = 1, 18 do
  local ok, g = pcall(gmt.GetGroup, gm, gid)
  if ok and g then
    for uid, mm in pairs(g.mails or g.mailDict or {}) do
      if type(mm) == 'table' and mm.rewardStatus == 0 then pend = pend + 1 end
    end
  end
end
pcall(rmt.SetAllReward, rm, true)
local done = 0
for gid = 1, 18 do
  if pcall(rmt.ReadAndRewardGroup, rm, gid) then done = done + 1 end
end
return 'unread='..un..' pend='..pend..' grupos='..done
"""

# Regalos de alianza: la lista es LAZY — fetch primero, luego claim-all.
LUA_GIFT_CHECK = r"""
local m = DataCenter.AllianceGiftDataManager
SFSNetwork.SendMessage(MsgDefines.AllianceGiftList)
local n = 0
for _, g in pairs(m.giftInfoList or {}) do
  if tonumber(g.receiveState) == 0 then n = n + 1 end
end
if n <= 0 then return 'sin regalos' end
local ok,err = pcall(SFSNetwork.SendMessage, MsgDefines.AllianceReceiveAllGift)
return 'regalos='..n..' sent='..tostring(ok)
"""

# Cierra ventanas de recompensa/resultado que quedan abiertas tras los claims.
# Generico por patron sobre UIManager.windows (solo ventanas ABIERTAS):
# la lista fija no alcanzaba — el modal real es UICommonRewardPopUp.
# keep = UI base del juego que jamas se debe cerrar.
LUA_DISMISS_REWARD = r"""
local um = UIManager.Instance
local mt = getmetatable(um).__index
local keep = {UIAlarm=1, UINoticeTips=1, UIMultiLanguageFloatingBall=1,
              TouchScreenEffect=1, MainUI_SU=1, UIWorldBlackTile=1,
              UIMainMiniMap=1, UIWorldPoint=1, UICommonMessageBar=1,
              UIChatNew=1}
local closed = {}
for name,w in pairs(um.windows) do
  local s = tostring(name)
  if not keep[s] and (s:match('Reward') or s:match('PopUp')
     or s:match('Result') or s:match('Award') or s:match('Gain')
     or s:match('Success') or s:match('Get')) then
    pcall(mt.DestroyWindow, um, s)
    closed[#closed+1] = s
  end
end
return 'cerradas='..tostring(#closed)..(#closed > 0
  and ':'..table.concat(closed, ',') or '')
"""

# Hospital: formato real capturado por sniffer al pulsar "curar" en la UI:
#   hospital.cure {arr={armyId=healNum,...}, gold=0}  (arr = mapa armyId->cantidad)
#   al.call.help qUUID,1,3,'1;0'  (pide ayuda de alianza a la cola nueva)
#   queue.ccd.m.new {isGold=0,qUUID,itemIDs='200241;6'}  (acelera con items)
#   queue.finish {uuid=qUUID}  (cobra la cola terminada)
# Lotes por defecto replican la seleccion del usuario (~2h de cola).
HEAL_BATCH = {'107207': 100, '107107': 32, '107007': 42}
LUA_HEAL = LUA_SU_FN + r"""
local hm = DataCenter.HospitalManager
local batch = {['107207']=100, ['107107']=32, ['107007']=42}
-- cobrar cola terminada primero (si quedo IsEnd sin cobrar)
-- OJO: la cola tiene uuid Y funcUuid — el mensaje capturado usa 'uuid'
local qd = DataCenter.QueueDataManager
local q = qd:GetQueueByType(NewQueueType.Hospital)
-- ayuda pendiente en cola corriendo: revisar ANTES del early-return —
-- con todos los heridos en tratamiento (dead=0) IsHaveInjuredSolider da
-- falso y la ayuda de la cola quedaba huérfana sin pedir
local hlp0 = DataCenter.AllianceHelpDataManager
local hlp0t = getmetatable(hlp0).__index
local solo_help = ''
if q and q.uuid and tonumber(q.isHelped) == 0 and tonumber(q.state) == 2
   and not (q.IsEnd and q:IsEnd()) then
  pcall(hlp0t.SendCallHelp, hlp0, q.uuid, 1, q.itemId)
  solo_help = ' help_pedida'
end
if not hm:IsHaveInjuredSolider() then return 'sin heridos'..solo_help end
local cobrada = 0
if q and q.uuid and q.IsEnd and q:IsEnd() then
  pcall(SFSNetwork.SendMessage, 'queue.finish', {uuid=q.uuid})
  cobrada = 1
end
local arr = {}
local total, espera = 0, 0
for id,h in pairs(hm.allHospital or {}) do
  local d = tonumber(h.dead) or 0
  local cur = tonumber(h.heal) or 0
  espera = espera + d
  if d > 0 and cur == 0 then
    local n = math.min(d, batch[tostring(id)] or 50)
    arr[tonumber(id)] = n
    total = total + n
  end
end
local hlp = DataCenter.AllianceHelpDataManager
local hlpt = getmetatable(hlp).__index
if total == 0 then
  -- sin lote nuevo: aun asi pedir ayuda si la cola corre y no esta pedida
  local help = ''
  if q and q.uuid and tonumber(q.isHelped) == 0 then
    pcall(hlpt.SendCallHelp, hlp, q.uuid, 1, q.itemId)
    help = ' help_pedida'
  end
  local su0 = 0
  if q and q.uuid and tonumber(q.state) == 2 and HEAL_SU_PLACEHOLDER
     and not (q.IsEnd and q:IsEnd())
     and _G.__su_fresh(q) then
    _G.__su_mark(q)
    su0 = _G.__su_apply(q, 4)
  end
  return string.format('cola ocupada o sin espera (espera=%d cobrada=%d su=%d)%s', espera, cobrada, su0, help)
end
local ok,e = pcall(SFSNetwork.SendMessage, 'hospital.cure', {arr=arr, gold=0})
-- re-leer la cola: el cure pudo crear/renovar uuid
local q2 = qd:GetQueueByType(NewQueueType.Hospital)
local helped, su = 0, 0
if q2 and q2.uuid then
  pcall(hlpt.SendCallHelp, hlp, q2.uuid, 1, q2.itemId)
  helped = 1
  if tonumber(q2.state) == 2 and HEAL_SU_PLACEHOLDER
     and not (q2.IsEnd and q2:IsEnd())
     and _G.__su_fresh(q2) then
    _G.__su_mark(q2)
    su = _G.__su_apply(q2, 4)
  end
end
return string.format('curando=%d espera=%d cobrada=%d help=%d su=%d sent=%s', total, espera, cobrada, helped, su, tostring(ok))
"""

# Reclama recompensas de eventos de radar terminados (state=1=FINISHED).
# El mensaje construye el SFSArray interno — pasar tabla Lua de uuids.
LUA_RADAR_CLAIM = r"""
local m = DataCenter.RadarCenterDataManager
local etm = DataCenter.DetectEventTemplateManager
local uuids = {}
local doing, ayudas = 0, 0
for k,e in pairs(m.events or {}) do
  if e.state == 1 then uuids[#uuids+1] = e.uuid
  elseif e.state == 0 then
    doing = doing + 1
    local t = etm:GetDetectEventTemplate(tonumber(e.eventId) or 0)
    if t and tonumber(t.type) == 19 then
      pcall(SFSNetwork.SendMessage, 'detect.event.help.start', e.uuid)
      pcall(SFSNetwork.SendMessage, 'detect.event.help.end', e.uuid)
      ayudas = ayudas + 1
    end
  end
end
local ok,err = true,''
if #uuids > 0 then
  ok,err = pcall(SFSNetwork.SendMessage, MsgDefines.BatchDetectEventRewardReceive, uuids)
end
return 'reclamando='..#uuids..' ayudas='..ayudas..' en_curso='..doing..' sent='..tostring(ok)..' '..tostring(err)
"""


class LastZAgent:
    def __init__(self):
        self.script = None
        self.session = None
        self.ready = threading.Event()
        self.reply = None
        self.reply_ev = threading.Event()
        self.installed = False
        self._nonce = 0
        self._pending = None
        self._last_reattach = 0.0
        self._suspect_cycles = 0
        self._srv_delta = 0.0        # segundos server-vs-epoch (de la sesion)
        self._srv_ts = 0.0           # ultima lectura del delta

    def attach(self):
        dev = frida.get_local_device()
        for p in dev.enumerate_processes():
            if p.name == GAME_PROC:
                self.session = dev.attach(p.pid)
                break
        if not self.session:
            raise SystemExit(f'No encuentro {GAME_PROC} — esta abierto el juego?')
        src = open(AGENT_JS, encoding='utf-8').read()
        self.script = self.session.create_script(src)
        self.script.on('message', self._on_msg)
        self.script.load()
        if not self.ready.wait(20):
            raise SystemExit('agent.js no respondio ready en 20s')
        print('[agente] conectado a', GAME_PROC, flush=True)

    def reattach(self):
        """El env de Lua se resetea en relogins y el listener muere. La unica
        via de reinstalar es un attach nuevo (1 entrega de schedule por attach)."""
        print('[agente] reattach — recuperando listener', flush=True)
        try:
            if self.script:
                self.script.unload()
        except Exception:
            pass
        try:
            if self.session:
                self.session.detach()
        except Exception:
            pass
        self.script = None
        self.session = None
        self.ready.clear()
        self.installed = False
        self.attach()
        self.ensure_installed()

    def _on_msg(self, msg, data):
        if msg.get('type') == 'send':
            p = msg.get('payload', {})
            if p.get('type') == 'ready':
                self.ready.set()
            elif p.get('type') == 'init_error':
                print('[agente] init_error:', p.get('error'), flush=True)
            elif p.get('type') == 'install':
                v = str(p.get('value', ''))
                self.installed = 'installed' in v or 'already' in v
                print('[agente] install:', v, flush=True)
            elif p.get('type') == 'result':
                v = p.get('value', '')
                # solo aceptar el resultado del comando pendiente (nonce);
                # resultados tardios de otros comandos se descartan
                if self._pending and (v.startswith('OK ' + self._pending + '|')
                                      or v.startswith('ERR ' + self._pending + '|')):
                    self.reply = v
                    self.reply_ev.set()
            elif p.get('type') == 'dbg':
                print('[dbg]', p.get('value'), flush=True)
        elif msg.get('type') == 'error':
            print('[agente] error JS:', msg.get('description'), flush=True)

    def ensure_installed(self, timeout=20):
        if self.installed:
            return True
        t0 = time.time()
        while time.time() - t0 < timeout:
            if self.installed:
                return True
            self.script.post({'type': 'cmd', 'code': '__install'})
            time.sleep(0.5)
        return False

    def exec(self, code, timeout=15, _retry=True):
        """Escribe el comando al archivo; el listener lo ejecuta en main thread
        y el resultado vuelve via Debug.Log -> hook -> send('result').
        Cada comando lleva nonce — resultados tardios de otros se ignoran."""
        self._nonce += 1
        nonce = 'N%d' % self._nonce
        # envolver: el retorno queda 'N<nonce>|true|<ret>' o 'N<nonce>|false|<err>'
        wrapped = ('local function __c()\n%s\nend\n'
                   'local __ok,__r=pcall(__c)\n'
                   "return '%s|'..tostring(__ok)..'|'..tostring(__r)") % (code, nonce)
        self.reply = None
        self.reply_ev.clear()
        self._pending = nonce
        try:
            for _w in range(10):
                try:
                    with open(CMD_FILE, 'w', encoding='utf-8') as f:
                        f.write(wrapped)
                    break
                except PermissionError:
                    time.sleep(0.15)  # otro proceso (watch) escribiendo a la vez
            if not self.reply_ev.wait(timeout):
                if not _retry:
                    return 'ERR timeout'
                # 1er reintento SIN reattach: el timeout suele ser juego
                # ocupado (lag/carga), no listener muerto. Reescribir el cmd.
                self.reply = None
                self.reply_ev.clear()
                try:
                    with open(CMD_FILE, 'w', encoding='utf-8') as f:
                        f.write(wrapped)
                except PermissionError:
                    pass
                self._pending = nonce
                if self.reply_ev.wait(30):
                    return self._unwrap_reply()
                self._pending = None
                # sigue sin responder -> listener muerto de verdad.
                # Reattach con cooldown anti-tormenta (churn de Frida attach
                # desestabiliza el juego si se repite en rafaga).
                now = time.time()
                if now - self._last_reattach < 60:
                    return 'ERR timeout (reattach en cooldown)'
                self._last_reattach = now
                try:
                    self.reattach()
                except Exception as e:
                    return 'ERR reattach: %s' % e
                return self.exec(code, timeout=timeout, _retry=False)
        finally:
            self._pending = None
        return self._unwrap_reply()

    def _unwrap_reply(self):
        r = self.reply or ''
        if r.startswith('OK '):
            r = r[3:]
        elif r.startswith('ERR '):
            return r
        # r = 'N<nonce>|true|<ret>' o 'N<nonce>|false|<err>'
        body = r.split('|', 2)
        if len(body) == 3:
            if body[1] == 'true':
                return body[2]
            return 'ERR ' + body[2]
        return r

    # ---- acciones de alto nivel ----

    def _donate_lua(self):
        return LUA_DONATE_ONE.replace(
            'GOLD_CAP_PLACEHOLDER', str(int(CFG.get('donate_gold_cap', 0))))

    # --- progreso VS por semana: general + por jugador ---------------
    VS_DAY_NAME = {0: 'vehiculo', 1: 'edificios', 2: 'ciencia',
                   3: 'heroes', 4: 'crecimiento', 5: 'combate', 6: 'prep'}

    def _vs_snapshot(self, state, now):
        """Cada ~30min vuelca el ranking VS del dia (ambas alianzas, por
        jugador) a ranking/vs/<YYYY-Www>/<fecha>_<tema>.csv — el ultimo
        snapshot del dia queda como marcador final. Ademas mantiene
        resumen.json de la semana con los totales por fecha."""
        if time.time() - float(state.get('vs_snap_ts', 0)) \
                < float(CFG.get('vs_snap_secs', 1800)):
            return
        r = self.exec(LUA_VS_DUMP) or ''
        if '||' not in r:
            return
        state['vs_snap_ts'] = time.time()

        def _parse(seg):
            rows = []
            for it in seg.split(';'):
                nm, _, sc = it.rpartition('=')
                if nm:
                    rows.append((nm.strip(), int(sc) if sc.isdigit() else 0))
            rows.sort(key=lambda x: -x[1])
            return rows

        parts = r.split('||')
        mine = _parse(parts[0][2:]) if parts[0].startswith('M|') else []
        foe = _parse(parts[1][2:]) if len(parts) > 1 \
            and parts[1].startswith('F|') else []
        if not mine and not foe:
            return

        iso = now.isocalendar()
        # ranking/ de la raiz del repo (el watch corre con cwd=bot/);
        # en exe la raiz del paquete ES la carpeta del exe
        root = BASE_DIR if FROZEN else os.path.dirname(
            os.path.dirname(os.path.abspath(__file__)))
        wdir = os.path.join(root, 'ranking', 'vs',
                            '%04d-W%02d' % (iso[0], iso[1]))
        os.makedirs(wdir, exist_ok=True)
        tema = self.VS_DAY_NAME.get(now.weekday(), '?')
        fcsv = os.path.join(wdir, '%s_%s.csv' % (now.date(), tema))
        with open(fcsv, 'w', newline='', encoding='utf-8') as f:
            w = csv.writer(f)
            w.writerow(['alianza', 'pos', 'nombre', 'score'])
            for i, (nm, sc) in enumerate(mine, 1):
                w.writerow(['mia', i, nm, sc])
            for i, (nm, sc) in enumerate(foe, 1):
                w.writerow(['rival', i, nm, sc])
            w.writerow(['total_mia', '', '', sum(s for _, s in mine)])
            w.writerow(['total_rival', '', '', sum(s for _, s in foe)])
        if _db:
            _db.save_vs(
                _RANK_DIR,
                datetime.datetime.now().isoformat(timespec='seconds'),
                str(now.date()), tema,
                [('mia', i, nm, sc) for i, (nm, sc) in enumerate(mine, 1)]
                + [('rival', i, nm, sc)
                   for i, (nm, sc) in enumerate(foe, 1)])

        # resumen semanal: un registro por fecha (ultimo gana)
        rj = os.path.join(wdir, 'resumen.json')
        res = {}
        if os.path.exists(rj):
            try:
                res = json.load(open(rj, encoding='utf-8'))
            except Exception:
                res = {}
        res[str(now.date())] = {
            'tema': tema,
            'mia': sum(s for _, s in mine), 'rival': sum(s for _, s in foe),
            'n_mia': len(mine), 'n_rival': len(foe),
            'top_mia': mine[0] if mine else None,
            'top_rival': foe[0] if foe else None,
            'ts': int(time.time())}
        with open(rj, 'w', encoding='utf-8') as f:
            json.dump(res, f, ensure_ascii=False, indent=1)
        self._watch_state_save(state)

    def _claims_lua(self):
        res_ok = (time.time() - getattr(self, '_res_last', 0)
                  >= CFG.get('res_collect_secs', 3600))
        return (LUA_WATCH_CLAIMS
                .replace('GOLD_CAP_PLACEHOLDER',
                         str(int(CFG.get('donate_gold_cap', 0))))
                .replace('RADAR_SAVE_PLACEHOLDER',
                         'true' if self._radar_save_day() else 'false')
                .replace('RES_GATE_PLACEHOLDER',
                         'true' if res_ok else 'false')
                .replace('ALERTS_PLACEHOLDER',
                         'true' if CFG.get('attack_alerts', True) else 'false')
                .replace('MARCH_PLACEHOLDER',
                         'true' if CFG.get('radar_march', True) else 'false'))

    def _game_now(self):
        """Hora DEL JUEGO (hora Apocalipsis ~UTC) — NO la hora local.
        UITimeManagerInstance.serverDeltaTime es el offset de la sesion;
        se refresca via exec cada ~5min. Fallback: UTC puro (delta=0)."""
        now = time.time()
        if now - self._srv_ts > 300:
            try:
                d = float(self.exec(
                    "return tostring(UITimeManagerInstance.serverDeltaTime)")
                    or 0)
                self._srv_delta = d
            except Exception:
                pass
            self._srv_ts = now
        return datetime.datetime.fromtimestamp(
            now + self._srv_delta, datetime.timezone.utc)

    def _radar_save_day(self):
        """Jueves y domingo (hora del JUEGO) los eventos FINISHED del radar
        se guardan: su claim puntua en el tema del dia VS siguiente
        (vie=crecimiento, lun=vehiculo). Gate: config radar_save_days."""
        return (CFG.get('radar_save_days', True)
                and self._game_now().weekday() in (3, 6))

    def _su_plan_lua(self):
        """Tabla Lua {tipo_cola -> {type2s a probar}} segun el dia VS.
        El server ignora en silencio type2 no aplicable (item intacto),
        asi que se listan familias candidatas y solo la correcta gasta."""
        plan = {}
        if CFG.get('heal_speedup', True):
            plan[3] = (4,)                       # hospital: curas
        if CFG.get('vs_day_speedups', True):
            wd = self._game_now().weekday()
            if wd == 2:                          # miercoles: ciencia
                plan[6] = (1, 3, 6, 7)
            elif wd == 4:                        # viernes: cualquier cola
                plan['*'] = (1, 3, 6, 7)
        rows = []
        for qt, t2s in plan.items():
            k = "'*'" if qt == '*' else str(qt)
            rows.append('[%s]={%s}' % (k, ','.join(str(t) for t in t2s)))
        return '{%s}' % ','.join(rows)

    def _su_lua(self, code):
        return (code
                .replace('HEAL_SU_PLACEHOLDER',
                         'true' if CFG.get('heal_speedup', True) else 'false')
                .replace('SU_PLAN_PLACEHOLDER', self._su_plan_lua()))

    def _toast(self, title, text):
        """Toast nativo de Windows (ToastNotificationManager) + sonido."""
        safe = (text.replace('&', '&amp;').replace('<', '&lt;')
                .replace('>', '&gt;').replace('"', '&quot;')
                .replace("'", "''"))
        try:
            ps = (
                "[Windows.UI.Notifications.ToastNotificationManager,"
                "Windows.UI.Notifications,ContentType=WindowsRuntime]|Out-Null;"
                "[Windows.Data.Xml.Dom.XmlDocument,"
                "Windows.Data.Xml.Dom,ContentType=WindowsRuntime]|Out-Null;"
                "$x=New-Object Windows.Data.Xml.Dom.XmlDocument;"
                "$x.LoadXml('<toast><visual><binding template=\"ToastGeneric\">"
                "<text>%s</text><text>%s</text></binding></visual>"
                "<audio src=\"ms-winsoundevent:Notification.Looping.Alarm\"/>"
                "</toast>');"
                "$t=[Windows.UI.Notifications.ToastNotification]::new($x);"
                "[Windows.UI.Notifications.ToastNotificationManager]::"
                "CreateToastNotifier('{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}"
                "\\WindowsPowerShell\\v1.0\\powershell.exe').Show($t)"
                % (title.replace('&', '&amp;').replace('<', '&lt;')
                   .replace('>', '&gt;').replace('"', '&quot;')
                   .replace("'", "''"), safe))
            subprocess.Popen(
                ['powershell', '-NoProfile', '-WindowStyle', 'Hidden', '-c', ps],
                creationflags=subprocess.CREATE_NO_WINDOW
                if hasattr(subprocess, 'CREATE_NO_WINDOW') else 0)
        except Exception as e:
            print('[watch] toast fallo: %s' % e, flush=True)

    def _alert_attack(self, inc):
        """Alerta visible de ataque entrante: toast NATIVO de Windows
        (ToastNotificationManager — el NotifyIcon/balloon esta silenciado
        por Focus Assist en Win10/11) + sonido de alarma + webhook opcional
        (alert_webhook en config — POST JSON, ej. Discord/Telegram)."""
        detalles = '; '.join(inc.split(','))
        msg = 'ATAQUE ENTRANTE: %s' % detalles
        self._toast('LAST Z', msg)
        url = CFG.get('alert_webhook', '')
        if url:
            try:
                import urllib.request
                urllib.request.urlopen(urllib.request.Request(
                    url, data=json.dumps(
                        {'content': msg, 'text': msg}).encode(),
                    headers={'Content-Type': 'application/json'}),
                    timeout=8)
            except Exception as e:
                print('[watch] webhook fallo: %s' % e, flush=True)

    def _kofi_check(self, state):
        """Polling de donaciones Ko-fi (via webhook.site). Throttle por
        state['kofi_next']; desactivado si config kofi_token vacio."""
        token = CFG.get('kofi_token', '')
        if not token:
            return
        now = time.time()
        if now < float(state.get('kofi_next', 0)):
            return
        state['kofi_next'] = now + float(CFG.get('kofi_poll_secs', 900))
        try:
            import kofi
            nuevos = kofi.poll(_RANK_DIR, token,
                               verify=CFG.get('kofi_verify', ''))
        except Exception as e:
            print('[watch] kofi err: %s' % e, flush=True)
            return
        for ev in nuevos:
            monto = '%s %s' % (ev.get('amount') or '?',
                               ev.get('currency') or '')
            nombre = ev.get('from_name') or '?'
            print('[kofi] %s %s — %s' % (ev.get('type'), nombre, monto),
                  flush=True)
            self._toast('KO-FI', '%s donó %s' % (nombre, monto))
            if CFG.get('kofi_thanks'):
                msg = ev.get('message') or ''
                txt = ('¡Gracias %s por el apoyo! ☕ %s'
                       % (nombre, ('— ' + msg) if msg else '')).strip()
                r = self.chat_send(txt, 'alliance')
                print('[kofi] gracias: %s' % r, flush=True)

    def _request_help_list(self):
        """otherHelpInfoList NO se auto-puebla — el server solo manda la
        lista cuando el cliente pide 'al.show.help' (lo que hace la UI al
        abrir el panel). Sin esto la lista queda vacia y nadie recibe ayuda.
        La respuesta llega async por push -> esperar antes de escanear."""
        self.exec("SFSNetwork.SendMessage(MsgDefines.AllianceShowHelp) "
                  "return 'ok'")
        time.sleep(1.5)

    def donate_all(self):
        for i in range(25):
            r = self.exec(self._donate_lua(), timeout=15)
            print(f'  donate[{i+1}]: {r}', flush=True)
            if 'agotado' in r or r.startswith('ERR'):
                break
            time.sleep(0.8)

    def mail_claim(self):
        print(' ', self.exec(LUA_MAIL_FETCH), flush=True)
        time.sleep(4)
        print(' ', self.exec(LUA_MAIL_CLAIM, timeout=30), flush=True)

    ROOMS = {
        'alliance': 'ChatInterface.getAllianceRoomId()',
        'r4r5': 'ChatManager2.Instance.Room.r4r5RoomId',
    }

    def _room_lua(self, room):
        return self.ROOMS.get(room, self.ROOMS['alliance'])

    def chat_send(self, text, room='alliance'):
        lua = ("local rid=%s "
               "local mgr=ChatInterface.getRoomMgr(rid) "
               "local m=mgr:CreateChatMessage({}) "
               "m.msg=%s m.roomId=rid m.media='' "
               "local ok,e=pcall(function() ChatManager2.Instance.Ctrl:OnChatSendMsg(m) end) "
               "return tostring(ok)..' '..tostring(e)") % (self._room_lua(room), _lua_literal(text))
        return self.exec(lua)

    def announce(self, text):
        """Publica en el tablon Anuncio de la alianza (R4+).
        Via real del boton 'publicar Anuncio' -> anuncio de texto:
        AllianceAnnouncementManager:SendUpdateAllianceNotice({type,content})."""
        lua = ("local m=DataCenter.AllianceAnnouncementManager "
               "local ok,e=pcall(m.SendUpdateAllianceNotice,m,{type=0,content=%s}) "
               "return tostring(ok)..' '..tostring(e)") % _lua_literal(text)
        return self.exec(lua)

    def chat_read(self, n=10, room='alliance'):
        lua = ("local rd=ChatInterface.getRoomData(%s) "
               "local out={} "
               "for i=math.max(1,#rd.msgs-%d),#rd.msgs do "
               "local m=rd.msgs[i] "
               "out[#out+1]='['..tostring(m.seqId)..'] '..tostring(m.senderName)..': '..tostring(m.msg):sub(1,80) "
               "end return table.concat(out,'\\n')") % (self._room_lua(room), n)
        return self.exec(lua)

    def chat_new(self, last_seq, room='alliance'):
        """Devuelve (ultimo_seq, [ (sender, msg) ]) de mensajes nuevos.
        Tope de 25 msgs y 5500 chars para nunca superar el limite de 8192B
        de Debug.Log en agent/index.ts (evita bucle infinito de reattach)."""
        lua = ("local rd=ChatInterface.getRoomData(%s) "
               "if not rd or not rd.msgs then return tostring(%d) end "
               "local out={} local last=%d local tot=0 "
               "for i=#rd.msgs,1,-1 do local m=rd.msgs[i] "
               "if not m or type(m.seqId)~='number' or m.seqId<=last then break end "
               "local txt=tostring(m.msg or ''):gsub('[\\r\\n\\t]+',' '):sub(1,200) "
               "local row=tostring(m.seqId)..'\\t'..tostring(m.senderName or ''):gsub('[\\r\\n\\t]+',' ')..'\\t'..txt "
               "if #out>=25 or tot+#row>5500 then break end "
               "out[#out+1]=row tot=tot+#row+1 "
               "end "
               "local top=rd.msgs[#rd.msgs] "
               "return tostring((top and type(top.seqId)=='number') and top.seqId or last)..'\\n'..table.concat(out,'\\n')") % (self._room_lua(room), last_seq, last_seq)
        r = self.exec(lua)
        if r.startswith('ERR'):
            return last_seq, []
        parts = r.split('\n', 1)
        try:
            new_seq = int(parts[0])
        except ValueError:
            return last_seq, []
        msgs = []
        if len(parts) > 1:
            for line in parts[1].split('\n'):
                f = line.split('\t')
                if len(f) == 3:
                    msgs.append((f[1], f[2]))
        return new_seq, list(reversed(msgs))

    LUA_MEMBERS_DUMP = r"""
local m = DataCenter.AllianceMemberDataManager
local out = {}
for uid, v in pairs(m.allianceMembers or {}) do
  out[#out+1] = table.concat({tostring(v.uid or uid),
    tostring(v.name or '?'), tostring(v.rank or 0),
    tostring(v.power or 0), tostring(v.armyKill or 0),
    tostring(v.mainCityLv or 0), tostring(v.online and 1 or 0),
    tostring(v.offLineTime or 0)}, '\t')
end
return table.concat(out, '\n')
"""

    LUA_DONATER_DUMP = r"""
local m = DataCenter.AllianceMemberDataManager
local out = {}
for uid, v in pairs(m.donaterRankList or {}) do
  out[#out+1] = tostring(v.name or '?') .. '\t' .. tostring(v.donaterScore or 0)
end
return table.concat(out, '\n')
"""

    def rank_export(self, outdir=None, quiet=False):
        """Las 4 tablas del ranking de alianza + roster, sin capturas:
        poder/matanzas se ordenan local; diario/semanal via DonaterRank.
        Ademas persiste el snapshot completo en SQLite (member_metrics)."""
        import csv, datetime
        fecha = datetime.date.today().isoformat()
        outdir = outdir or os.path.join(_RANK_DIR, 'historial', fecha)
        os.makedirs(outdir, exist_ok=True)
        roster_csv = os.path.join(_RANK_DIR, 'miembros_todos.csv')

        mems = []
        for ln in (self.exec(self.LUA_MEMBERS_DUMP) or '').splitlines():
            p = ln.split('\t')
            if len(p) >= 8:
                mems.append(p)
        if not mems:
            return 0

        def _num(v):
            try:
                return int(float(v or 0))
            except Exception:
                return 0

        def write_rank(path, rows, key_idx, name_idx=1):
            rows = sorted(rows, key=lambda p: -_num(p[key_idx]))
            with open(path, 'w', newline='', encoding='utf-8-sig') as f:
                w = csv.writer(f)
                w.writerow(['rank', 'nombre', 'valor'])
                for i, p in enumerate(rows, 1):
                    w.writerow([i, p[name_idx], _num(p[key_idx])])
            return len(rows)
        n_pow = write_rank(os.path.join(outdir, 'poder.csv'), mems, 3)
        n_kil = write_rank(os.path.join(outdir, 'matanzas.csv'), mems, 4)

        # roster (formato scrape_members): nombre,nivel,poder_M,ultima_conexion
        now = time.time()
        with open(roster_csv, 'w', newline='', encoding='utf-8-sig') as f:
            w = csv.writer(f)
            w.writerow(['nombre', 'nivel', 'poder_M', 'ultima_conexion'])
            for p in sorted(mems, key=lambda p: -_num(p[3])):
                if p[6] == '1':
                    conn = 'En linea'
                else:
                    dt = max(0, now - _num(p[7]) / 1000)
                    if dt < 3600:
                        conn = 'Hace %dmin' % (dt // 60)
                    elif dt < 86400:
                        conn = 'Hace %dh' % (dt // 3600)
                    else:
                        conn = '%dd' % (dt // 86400)
                w.writerow([p[1], p[5], p[3], conn])

        # contribucion: el server responde async -> esperar y leer la lista
        def donater(msgdef, fname):
            self.exec("pcall(SFSNetwork.SendMessage, MsgDefines.%s) return 'ok'"
                      % msgdef)
            time.sleep(2)
            rows = [ln.split('\t') for ln in
                    (self.exec(self.LUA_DONATER_DUMP) or '').splitlines()
                    if '\t' in ln]
            n = write_rank(os.path.join(outdir, fname), rows, 1, 0)
            by_name = {r[0]: _num(r[1]) for r in rows if r[0]}
            return n, by_name
        n_dia, dia_map = donater('DailyAllianceDonaterRank', 'diario.csv')
        n_sem, sem_map = donater('WeekAllianceDonaterRank', 'semanal.csv')

        if _db:
            ts_iso = datetime.datetime.now().isoformat(timespec='seconds')
            db_rows = [
                (p[0], p[1], _num(p[2]), _num(p[5]), _num(p[3]), _num(p[4]),
                 dia_map.get(p[1], 0), sem_map.get(p[1], 0),
                 1 if p[6] == '1' else 0, _num(p[7]))
                for p in mems
            ]
            _db.save_member_metrics(_RANK_DIR, ts_iso, fecha, db_rows)

        if not quiet:
            print('[rank] %s: poder=%d matanzas=%d diario=%d semanal=%d roster=%d'
                  % (outdir, n_pow, n_kil, n_dia, n_sem, len(mems)), flush=True)
        return len(mems)

    def _rank_snapshot(self, state):
        """Cada ~30min exporta poder/matanzas/contribucion diaria+semanal
        para que la pestana Informes del dashboard siempre muestre datos
        completos (no solo VS)."""
        if time.time() - float(state.get('rank_snap_ts', 0)) \
                < float(CFG.get('rank_snap_secs', 1800)):
            return
        n = self.rank_export(quiet=True)
        if n > 0:
            state['rank_snap_ts'] = time.time()
            self._watch_state_save(state)
            print('[watch] rank snapshot: %d miembros (poder/matanzas/contrib)'
                  % n, flush=True)

    LUA_PRESENCE = r"""
local m = DataCenter.AllianceMemberDataManager
local out = {}
for uid, v in pairs(m.allianceMembers or {}) do
  out[#out+1] = tostring(uid) .. '\t' .. tostring(v.name or '?')
    .. '\t' .. tostring(v.online and 1 or 0)
end
return table.concat(out, '\n')
"""

    PRESENCE_LOG = os.path.join(_RANK_DIR, 'presencia_log.csv')

    def _presence_snapshot(self):
        """-> {uid: (name, online_bool)}"""
        snap = {}
        for ln in (self.exec(self.LUA_PRESENCE) or '').splitlines():
            p = ln.split('\t')
            if len(p) == 3:
                snap[p[0]] = (p[1], p[2] == '1')
        return snap

    def _presence_log(self, uid, name, evento):
        import csv, datetime
        ts = datetime.datetime.now().isoformat(timespec='seconds')
        if _db:
            _db.log_presence(_RANK_DIR, ts, uid, name, evento)
        try:
            new = not os.path.exists(self.PRESENCE_LOG)
            with open(self.PRESENCE_LOG, 'a', newline='', encoding='utf-8-sig') as f:
                w = csv.writer(f)
                if new:
                    w.writerow(['ts', 'uid', 'nombre', 'evento'])
                w.writerow([ts, uid, name, evento])
        except PermissionError:
            # archivo abierto en Excel/editor — no matar el watch por el log
            if not getattr(self, '_pres_log_warned', False):
                self._pres_log_warned = True
                print('[presencia] log bloqueado (abierto en otro programa?)',
                      flush=True)

    _WATCH_STATE = os.path.join(_RANK_DIR, '.watch_state.json')

    def _watch_state_load(self):
        try:
            s = json.load(open(self._WATCH_STATE, encoding='utf-8'))
            if s.get('date') != str(datetime.date.today()):
                s = {}      # otro dia -> estado limpio
            return s
        except Exception:
            return {}

    def _watch_state_save(self, s):
        try:
            s['date'] = str(datetime.date.today())
            json.dump(s, open(self._WATCH_STATE, 'w', encoding='utf-8'))
        except Exception:
            pass

    def _news_check(self, state, chat):
        """Vigila el centro de noticias oficial (feed JSON, sin exec al juego).
        1a pasada = baseline silencioso; despues publica items nuevos —
        los posts de codigo llevan el gift code extraido del cuerpo."""
        d = _news_fetch()
        if not d:
            return
        items = (d.get('latest_content') or []) + \
            (d.get('version_announce') or [])
        if 'news_seen' not in state:
            state['news_seen'] = [i.get('id') for i in items
                                  if i.get('id')][-50:]
            self._watch_state_save(state)
            print('[news] baseline: %d items' % len(state['news_seen']),
                  flush=True)
            return
        seen = set(state['news_seen'])
        new = [i for i in items if i.get('id') and i['id'] not in seen]
        for it in new:
            seen.add(it['id'])
            msg = _news_message(it, _news_fetch(it['id']))
            print('[news] %s' % msg, flush=True)
            if chat == 'auto':
                r = self.announce(msg)
                print(' ', r, flush=True)
        if new:
            state['news_seen'] = list(seen)[-60:]
            self._watch_state_save(state)

    def watch(self, interval=45, chat='suggest', chat_interval=15,
              rooms=('alliance', 'r4r5')):
        """Daemon unico (evita colisiones de canal):
        - cada `interval` s: ayudas, radar, correo, regalos (claims consolidados)
        - hooks push de colas + barrido de colas cada 4 ticks (60s)
        - cada `chat_interval` s: lee chats nuevos; chat='suggest' sugiere,
          chat='auto' responde, chat='off' solo imprime."""
        me_raw = (self.exec(
            "return tostring(LuaEntry and LuaEntry.Player "
            "and LuaEntry.Player.name or '')") or '').strip()
        me = me_raw if (me_raw and not me_raw.startswith('ERR')) else 'Tr3w0L'
        presence = self._presence_snapshot()  # baseline: marca 'base', no 'conecto'
        for uid, (name, on) in presence.items():
            if on:
                self._presence_log(uid, name, 'base')
        print('[watch] presencia: %d conectados ahora' %
              sum(1 for _, on in presence.values() if on), flush=True)
        lasts = {}
        for room in rooms:
            r = self.exec(
                "local rd=ChatInterface.getRoomData(%s) "
                "return tostring(rd and rd.msgs[#rd.msgs] and rd.msgs[#rd.msgs].seqId or 0)" % self._room_lua(room))
            lasts[room] = int(r) if r.isdigit() else 0
        print('[watch] claims cada %ss | chats %s cada %ss (mode=%s) | baselines %s'
              % (interval, '+'.join(rooms), chat_interval, chat, lasts), flush=True)
        gnow = self._game_now()
        tip = VS_TIPS.get(_bot_lang(), VS_TIPS['en']).get(gnow.weekday())
        if tip:
            print('[watch] hoy(%s juego): %s'
                  % (gnow.strftime('%H:%M'), tip), flush=True)
        if self._radar_save_day():
            print('[watch] radar: dia de guardado — los FINISHED se '
                  'acumulan para manana', flush=True)
        print('[watch] hooks colas: %s' % self.exec(self._su_lua(LUA_HOOK_QUEUES)),
              flush=True)
        claim_every = max(1, int(round(interval / chat_interval)))
        # estado persistido: un reinicio no repite briefing/alertas del dia
        state = self._watch_state_load()
        last_vs_date = state.get('vs_date')
        last_alert_ts = state.get('alert_ts', 0)
        if CFG.get('news_watch', True):
            self._news_check(state, chat)   # baseline (o atraso al reiniciar)
        history = {room: collections.deque(maxlen=12) for room in rooms}
        last_sent = {}      # room -> ts del ultimo mensaje auto-enviado
        AUTO_COOLDOWN = int(CFG.get('auto_cooldown_sec', 120))
        tick = 0
        try:
            while True:
                time.sleep(chat_interval)
                tick += 1
                # --- chats nuevos ---
                for room in rooms:
                    lasts[room], msgs = self.chat_new(lasts[room], room)
                    for sender, text in msgs:
                        if sender != me:
                            print('[%s] %s: %s' % (room, sender, text), flush=True)
                        history[room].append((sender, text))
                        # '!bot <pregunta>' desde la propia cuenta = prueba:
                        # el bot normalmente ignora sender==me; este prefijo
                        # fuerza respuesta (sin cooldown) sin riesgo de loop —
                        # sus respuestas nunca empiezan con '!bot'.
                        test_cmd = (sender == me and
                                    text.lower().startswith('!bot'))
                        if (sender == me and not test_cmd) or chat == 'off':
                            continue
                        q = text[4:].strip() if test_cmd else text
                        ans = responder(q, sender, context=history[room],
                                        force=test_cmd)
                        if ans:
                            if chat == 'auto':
                                if not test_cmd and \
                                        time.time() - last_sent.get(room, 0) < AUTO_COOLDOWN:
                                    print('[auto-cooldown@%s] %s (no enviado)'
                                          % (room, ans), flush=True)
                                    continue
                                print('[chat->%s] %s' % (room, ans), flush=True)
                                r = self.chat_send(ans, room)
                                print(' ', r, flush=True)
                                if not r.startswith('ERR'):
                                    last_sent[room] = time.time()
                                    history[room].append((me, ans))
                            else:
                                print('[sugerido@%s] %s' % (room, ans), flush=True)
                # --- presencia: transiciones on/off ---
                snap = self._presence_snapshot()
                if snap and snap != presence:
                    # artefacto de relogin: allianceMembers llega con todos
                    # offline momentaneamente -> no loguear offs masivos.
                    # Pero si persiste ~2min es un apagon real -> aceptarlo.
                    n_off = sum(1 for uid, (nm, on) in snap.items()
                                if not on
                                and presence.get(uid, (nm, False))[1])
                    if n_off >= 7 and self._suspect_cycles < 8:
                        self._suspect_cycles += 1
                        print('[presencia] %d offs a la vez — snapshot de '
                              'relogin ignorado (%d)' % (n_off,
                              self._suspect_cycles), flush=True)
                    else:
                        self._suspect_cycles = 0
                        for uid, (name, on) in snap.items():
                            prev = presence.get(uid)
                            if prev is None or prev[1] != on:
                                ev = 'conecto' if on else 'desconecto'
                                self._presence_log(uid, name, ev)
                                print('[presencia] %s %s (%d online)'
                                      % (name, ev, sum(
                                          1 for _, o in snap.values() if o)),
                                      flush=True)
                        presence = snap
                # --- briefing VS diario (una vez al dia DE JUEGO, desde las 8h server) ---
                if chat == 'auto' and CFG.get('vs_briefing', True):
                    now = self._game_now()
                    lang = _bot_lang()
                    if str(now.date()) != last_vs_date and now.hour >= 8:
                        tip = VS_TIPS.get(lang, VS_TIPS['en']).get(
                            now.weekday())
                        if tip:
                            r = self.chat_send(tip, 'alliance')
                            if not r.startswith('ERR'):
                                last_vs_date = str(now.date())
                                state['vs_date'] = last_vs_date
                                self._watch_state_save(state)
                                print('[vs->alliance] %s' % tip, flush=True)
                    # alertas programadas (ej. escudo cada 2h el viernes)
                    al = VS_ALERTS.get(lang, VS_ALERTS['en']).get(
                        now.weekday())
                    if (al and al[0] <= now.hour < al[1]
                            and time.time() - last_alert_ts >= al[2] * 3600):
                        r = self.chat_send(al[3], 'alliance')
                        if not r.startswith('ERR'):
                            last_alert_ts = time.time()
                            state['alert_ts'] = last_alert_ts
                            self._watch_state_save(state)
                            print('[alert->alliance] %s' % al[3],
                                  flush=True)
                # --- noticias oficiales: cada ~8min (HTTP, no exec) ---
                if CFG.get('news_watch', True) and tick % 32 == 0:
                    self._news_check(state, chat)
                # --- colas: red de seguridad cada 4 ticks (~60s) ---
                # Los hooks push cubren el caso instantaneo; esto cubre
                # colas ya terminadas al relogin (no emiten push) y
                # reintentos de ayuda que el dedup marco pero el server rechazo.
                if tick % 4 == 0:
                    qrep = self.exec(self._su_lua(LUA_WATCH_QUEUES))
                    qkv = dict(p.split('=', 1) for p in qrep.split(';')
                               if '=' in p)
                    if qkv.get('fin', '0') != '0':
                        print('[watch] colas cobradas: %s' % qkv['fin'],
                              flush=True)
                    if qkv.get('help', '0') != '0':
                        print('[watch] ayuda colas: %s pedidas'
                              % qkv['help'], flush=True)
                    if qkv.get('cure', '0') != '0':
                        print('[watch] hospital: curando=%s' % qkv['cure'],
                              flush=True)
                # --- claims consolidados: 1 exec -> reporte 'k=v;k=v' ---
                if tick % claim_every == 0:
                    self._request_help_list()   # refresh async de la lista
                    rep = self.exec(self._claims_lua())
                    kv = dict(p.split('=', 1) for p in rep.split(';')
                              if '=' in p)
                    # identidad (alianza/jugador) — el dashboard la muestra;
                    # se imprime solo cuando cambia
                    for ikey, fmt in (('ally', '[watch] ally: %s'),
                                      ('me', '[watch] me: %s'),
                                      ('pwf', '[watch] pwf: %s')):
                        v = kv.get(ikey)
                        if v and v != state.get(ikey):
                            state[ikey] = v
                            self._watch_state_save(state)
                            print(fmt % v.replace('|', ' | '), flush=True)
                    if kv.get('help', '0') != '0':
                        print('[watch] help: %s ayudadas' % kv['help'],
                              flush=True)
                    acc = kv.get('acc')
                    if acc and acc.isdigit() and kv.get('helpNum') != '0':
                        prev = state.get('acc_point')
                        if prev != int(acc):
                            state['acc_point'] = int(acc)
                            self._watch_state_save(state)
                            print('[watch] moneda alianza: %s%s' % (
                                acc, (' (+%d)' % (int(acc) - prev))
                                if isinstance(prev, int) else ''), flush=True)
                    don = kv.get('donate')
                    if don:
                        tid = kv.get('tech', '')
                        tname = _tech_names().get(tid)
                        tag = tname or ('id nuevo — dime el nombre'
                                        if tid else '')
                        print('[watch] %s | %s' % (don, tag), flush=True)
                        if tid and tid != state.get('tech_seen'):
                            state['tech_seen'] = tid
                            self._watch_state_save(state)
                            print('[watch] tech marcada: %s%s' % (
                                tid, ' (%s)' % tname if tname else ''),
                                flush=True)
                    dn = kv.get('dnext')
                    if dn and dn.lstrip('-').isdigit() and \
                            0 < int(dn) <= 300:
                        print('[watch] proximas donaciones en ~%ds'
                              % int(dn), flush=True)
                    if kv.get('radar', '0') != '0':
                        print('[watch] radar: reclamando=%s' % kv['radar'],
                              flush=True)
                    if kv.get('radarsaved', '0') != '0':
                        print('[watch] radar: %s FINISHED guardados para '
                              'el VS de manana' % kv['radarsaved'],
                              flush=True)
                    if kv.get('mail'):
                        print('[watch] mail: %s' % kv['mail'], flush=True)
                    if kv.get('gift', '0') != '0':
                        print('[watch] gift: reclamados=%s' % kv['gift'],
                              flush=True)
                    if kv.get('fxskill', '0') != '0':
                        print('[watch] hero-fx: usados=%s (fuel/recursos)'
                              % kv['fxskill'], flush=True)
                    if kv.get('res', '0') != '0':
                        self._res_last = time.time()
                        print('[watch] recursos base: recolectados',
                              flush=True)
                    if kv.get('radarhelp', '0') != '0':
                        print('[watch] radar: ayudas enviadas=%s'
                              % kv['radarhelp'], flush=True)
                    if kv.get('tasks', '0') != '0':
                        print('[watch] tareas: reclamadas=%s' % kv['tasks'],
                              flush=True)
                    if kv.get('gather', '0') != '0':
                        print('[watch] recoleccion: recompensas=%s'
                              % kv['gather'], flush=True)
                    if kv.get('marchok', '0') != '0':
                        print('[watch] MARCHA radar: enviadas=%s'
                              % kv['marchok'], flush=True)
                    if kv.get('marchwait', '0') != '0':
                        print('[watch] marcha radar: %s eventos sin '
                              'formacion libre' % kv['marchwait'], flush=True)
                    if kv.get('inc'):
                        # ataques NUEVOS hacia mi: 'nombre|abbr|eta_s,...'
                        print('[watch] *** ATAQUE ENTRANTE: %s ***'
                              % kv['inc'], flush=True)
                        self._alert_attack(kv['inc'])
                    vsme = kv.get('vsme')
                    if vsme and vsme.lstrip('-').isdigit():
                        cur = int(vsme)
                        prev = state.get('vsme')
                        # nuevo dia VS: el score diario resetea a 0
                        if prev is not None and cur < prev:
                            print('[watch] VS: nuevo dia — score '
                                  'reiniciado', flush=True)
                            state['vs_day_total'] = 0
                            prev = 0
                        if prev != cur or (cur == 0 and state.get('vsme') != 0):
                            if prev is None or int(prev or 0) == 0:
                                print('[watch] VS hoy: yo=%d | '
                                      'equipo=%s vs rival=%s'
                                      % (cur, kv.get('vsteam', '?'),
                                         kv.get('vsfoe', '?')), flush=True)
                                state['vs_day_total'] = cur
                            else:
                                state['vs_day_total'] = (
                                    state.get('vs_day_total', 0)
                                    + cur - int(prev))
                                print('[watch] VS: %+d pts (hoy=%d | '
                                      'equipo=%s vs rival=%s)'
                                      % (cur - int(prev), cur,
                                         kv.get('vsteam', '?'),
                                         kv.get('vsfoe', '?')), flush=True)
                            state['vsme'] = cur
                            self._watch_state_save(state)
                    # snapshot VS por jugador (throttle ~30min interno)
                    try:
                        self._vs_snapshot(state, self._game_now())
                    except Exception as e:
                        print('[watch] vs_snapshot err: %s' % e, flush=True)
                    # snapshot metricas alianza: poder, matanzas, contribucion
                    try:
                        self._rank_snapshot(state)
                    except Exception as e:
                        print('[watch] rank_snapshot err: %s' % e, flush=True)
                    # donaciones Ko-fi (throttle ~15min interno)
                    try:
                        self._kofi_check(state)
                    except Exception as e:
                        print('[watch] kofi err: %s' % e, flush=True)
                # --- caza de boss ("bummer"): DESACTIVADA — el find del
                # server devuelve bosses ya muertos y las marchas eran
                # no-op; el usuario prefirio quitarla ---
                # --- cerrar popups de recompensa: cada tick ---
                # Los sends de claims/colas son ASYNC: el modal
                # (UICommonRewardPopUp) lo abre la respuesta del server
                # despues del exec — por eso el cierre corre aqui, al
                # final del tick, cuando las ventanas ya existen.
                d = self.exec(LUA_DISMISS_REWARD)
                if d and not d.rstrip().endswith('=0'):
                    print('[watch] popup %s' % d, flush=True)
        except KeyboardInterrupt:
            print('[watch] detenido', flush=True)

    def chatbot(self, auto=False, interval=15, rooms=('alliance', 'r4r5')):
        """Alias: solo-vigilancia de chats (mismo daemon, sin claims)."""
        self.watch(interval=999999, chat='auto' if auto else 'suggest',
                   chat_interval=interval, rooms=rooms)

    def send(self, msgname, *params):
        """Envia un MsgDefines.* — el server valida; sin riesgo si no hay nada."""
        lua = 'local p={...} local ok,e=pcall(SFSNetwork.SendMessage,MsgDefines.%s%s) return tostring(ok)' % (
            msgname, ''.join(',' + _lua_literal(p) for p in params))
        return self.exec(lua)

    def daily(self):
        """Rutina diaria completa: tareas, recompensas, recoleccion."""
        print('== 1/9 donaciones alianza ==', flush=True)
        self.donate_all()
        print('== 2/9 ayuda a aliados ==', flush=True)
        self._request_help_list()   # sin esto otherHelpInfoList llega vacia
        print(' ', self.exec(LUA_HELPALL), flush=True)
        print('== 3/9 correo ==', flush=True)
        self.mail_claim()
        print('== 4/9 quest diarias (claim-all real) ==', flush=True)
        print(' ', self.send('DailyQuestGetAllReward'), flush=True)
        print('== 5/9 actividad diaria + regalos alianza ==', flush=True)
        print(' ', self.send('TaskRewardGetDayAct'), flush=True)
        print(' ', self.send('AllianceReceiveAllGift'), flush=True)
        print('== 6/9 VIP + pase de batalla + pve ==', flush=True)
        print(' ', self.send('VipGetEveryDayReward'), flush=True)
        print(' ', self.send('ReceiveBattlePassAllReward'), flush=True)
        print(' ', self.send('PveTaskRewardGetAll'), flush=True)
        print('== 7/9 radares (claim terminados) ==', flush=True)
        print(' ', self.exec(LUA_RADAR_CLAIM), flush=True)
        print('== 8/9 recoleccion de recursos + combustible ==', flush=True)
        print(' ', self.exec(
            "local m=DataCenter.BuildManager "
            "local ok,e=pcall(function() return m:UseNewResBatchCollect() end) "
            "local hes=DataCenter.HeroEffectSkillManager local fx=0 "
            "for id,d in pairs(hes.dataDict or {}) do "
            "if hes:CanUse(id) and (tonumber(d.num) or 0)>0 then "
            "pcall(function() hes:Use(id) end) fx=fx+1 end end "
            "return 'collect='..tostring(ok)..' '..tostring(e)..' hero-fx='..fx"),
            flush=True)
        print('== 9/9 cerrar popups + estado final ==', flush=True)
        time.sleep(2)   # el modal lo abre la respuesta async del server
        print(' ', self.exec(LUA_DISMISS_REWARD), flush=True)
        print(' ', self.exec(LUA_STATUS), flush=True)


# ---- base de conocimiento (lastzguides.com) ----
# patrones (lower, substring/regex) -> respuesta. Conservador: solo match claro.
KB = [
    # donacion alianza
    (r'(donat|donaci|alianza.*tec|tech.*allian|como.*don)',
     'donaciones alianza: Alianza > Tecnologia > donar recurso (20/dia). NUNCA el boton de diamantes — usa el de recursos'),
    # ayuda
    (r'(help|ayuda|assist)',
     'ayuda alianza: Alianza > Ayuda > boton dorado ayuda a todos. Prioriza las naranjas, dan mas'),
    # hq
    (r'(hq|headquarter|cuartel|upgrade.*main)',
     'HQ primero siempre: sube HQ antes que otra cosa, los requisitos estan en la guia de HQ de lastzguides'),
    # arena
    (r'(arena)',
     'arena: 5 victorias/dia, usa el refresh gratis para buscar rivales debiles — victoria facil cuenta igual'),
    # radar
    (r'(radar)',
     'radar: cada 8h. Guarda eventos domingo/jueves y reclama lunes/viernes para puntos de Alliance Duel'),
    # furylord
    (r'(furylord|fury)',
     'furylord: 4 ataques/dia, activa buff de ataque antes y usa heroes de la faccion con 50% bonus'),
    # escudo
    (r'(shield|escudo|protecc)',
     'escudos: compra en la tienda de alianza con puntos, guarda diamantes para el de larga duracion los viernes antes de SVS'),
    # gather/recursos
    (r'\b(gather|recolect|recurso|recursos|resource|resources|minas?)\b',
     'recursos: manten 4 minas ocupadas y tropas recolectando siempre. Prioriza minas de mayor nivel'),
    # teleport
    (r'(teleport|teletransporte|mover)',
     'teleport: el sabado hay teleport gratis cross-server (Enemy Buster). Los normales se compran en tienda alianza'),
    # heroes
    (r'(hero|heroe|que hero|best hero|mejor hero)',
     'heroes S4: mira el tier list de lastzguides.com — invierte en tu faccion principal, no disperses'),
    # tropas
    (r'(troop|tropa|train|entren)',
     'tropas: entrena siempre al tier mas alto disponible, nunca pares las colas de entrenamiento'),
    # kvk/svs
    (r'(svs|kvk|server vs|capital)',
     'SVS: guerra de servidores — escudo antes de dormir, tropas fuera en rallies o minas aliadas, nada en ciudad'),
    # duel
    (r'(duel|alliance duel|duelo)',
     'Alliance Duel: sigue el tema del dia (es la guia de lastzguides) — no gastes recursos guardados fuera de tema'),
    # codigos
    (r'(gift.?code|redeem|canje|codigo.*regalo|codigos?\s+(activ|nuevo|de\s+regalo))',
     'codigos: en lastzguides.com/codes hay lista activa — se canjean en Gift Center con tu UID'),
    # investigacion
    (r'(research|investig|tech|tecnolog|lab)',
     'investigacion: prioridad = Peace Shield y Urgent Rescue primero; usa el planner de lastzguides para el orden'),
]

import re as _re
import subprocess
import collections, csv, datetime, json
import urllib.request, urllib.parse

# lms.exe es app de consola: bajo pythonw (sin consola) cada subprocess.run
# abre una ventana nueva que parpadea. CREATE_NO_WINDOW lo evita en Windows.
_NO_WIN = ({'creationflags': subprocess.CREATE_NO_WINDOW}
           if hasattr(subprocess, 'CREATE_NO_WINDOW') else {})

VS_TIPS = {
 'es': {
    0: "VS Día 1 (Vehículo): abre cofres de componentes y chips hoy, usa llaves doradas y reclama el radar que guardaste ayer.",
    1: "VS Día 2 (Edificios): completa construcciones y el HQ pendiente, usa speedups de construcción y los refresh de bounty para misiones naranjas.",
    2: "VS Día 3 (Ciencia): HOY se gastan los badges y speedups de investigación. 4 trades naranja intercity = 1.2M puntos fáciles.",
    3: "VS Día 4 (Héroes): fragmentos, núcleos y libros de habilidad en tus 5 principales. Ojo: guarda el radar para mañana.",
    4: "VS Día 5 (Crecimiento): entrena tropas, usa speedups de cualquier tipo y reclama el radar guardado de ayer.",
    5: "VS Día 6 (Combate): a matar tropas enemigas, TvT y bounties naranjas. Hoy hay teleport gratis cross-server.",
    6: "Domingo de preparación: guarda el radar para mañana (Día 1 Vehículo), carga fuel y deja cofres de componentes sin abrir.",
 },
 'en': {
    0: "VS Day 1 (Vehicle): open component chests and chips today, use golden keys and claim the radar you saved yesterday.",
    1: "VS Day 2 (Buildings): finish constructions and pending HQ, use building speedups and bounty refreshes for orange missions.",
    2: "VS Day 3 (Science): TODAY spend badges and research speedups. 4 orange intercity trades = 1.2M easy points.",
    3: "VS Day 4 (Heroes): fragments, cores and skill books on your top 5. Heads up: save the radar for tomorrow.",
    4: "VS Day 5 (Growth): train troops, use any speedups and claim yesterday's saved radar.",
    5: "VS Day 6 (Combat): kill enemy troops, TvT and orange bounties. Free cross-server teleport today.",
    6: "Prep Sunday: save radar for tomorrow (Day 1 Vehicle), load fuel and leave component chests unopened.",
 },
 'pt': {
    0: "VS Dia 1 (Veículo): abra baús de componentes e chips hoje, use chaves douradas e resgate o radar que guardou ontem.",
    1: "VS Dia 2 (Construções): conclua construções e o HQ pendente, use aceleradores de construção e refrescos de bounty para missões laranja.",
    2: "VS Dia 3 (Ciência): HOJE se gastam badges e aceleradores de pesquisa. 4 trocas laranja intercity = 1.2M pontos fáceis.",
    3: "VS Dia 4 (Heróis): fragmentos, núcleos e livros de habilidade nos seus 5 principais. Atenção: guarde o radar para amanhã.",
    4: "VS Dia 5 (Crescimento): treine tropas, use aceleradores de qualquer tipo e resgate o radar guardado de ontem.",
    5: "VS Dia 6 (Combate): mate tropas inimigas, TvT e bounties laranja. Hoje há teleport grátis entre servidores.",
    6: "Domingo de preparação: guarde o radar para amanhã (Dia 1 Veículo), carregue fuel e deixe os baús de componentes fechados.",
 },
 'vi': {
    0: "VS Ngày 1 (Xe cộ): mở rương linh kiện và chip hôm nay, dùng chìa vàng và nhận radar đã giữ từ hôm qua.",
    1: "VS Ngày 2 (Công trình): hoàn thành công trình và HQ đang dở, dùng tăng tốc xây dựng và làm mới bounty cho nhiệm vụ cam.",
    2: "VS Ngày 3 (Khoa học): HÔM NAY dùng badge và tăng tốc nghiên cứu. 4 giao dịch cam intercity = 1.2M điểm dễ.",
    3: "VS Ngày 4 (Tướng): mảnh, lõi và sách kỹ năng cho top 5. Lưu ý: giữ radar cho ngày mai.",
    4: "VS Ngày 5 (Phát triển): huấn luyện quân, dùng mọi loại tăng tốc và nhận radar đã giữ hôm qua.",
    5: "VS Ngày 6 (Chiến đấu): giết quân địch, TvT và bounty cam. Hôm nay teleport liên server miễn phí.",
    6: "Chủ nhật chuẩn bị: giữ radar cho ngày mai (Ngày 1 Xe cộ), nạp fuel và để nguyên rương linh kiện.",
 },
 'tr': {
    0: "VS Gün 1 (Araç): bugün bileşen sandıklarını ve çipleri aç, altın anahtarları kullan ve dün sakladığın radarı al.",
    1: "VS Gün 2 (Binalar): inşaatları ve bekleyen HQ'yu bitir, inşaat hızlandırmaları ve turuncu görevler için bounty yenilemeleri kullan.",
    2: "VS Gün 3 (Bilim): rozetler ve araştırma hızlandırmaları BUGÜN harcanır. 4 turuncu şehirlerarası takas = 1.2M kolay puan.",
    3: "VS Gün 4 (Kahramanlar): ilk 5 kahramanına parça, çekirdek ve yetenek kitabı. Not: radarı yarına sakla.",
    4: "VS Gün 5 (Büyüme): asker eğit, her tür hızlandırmayı kullan ve dünkü saklı radarı al.",
    5: "VS Gün 6 (Savaş): düşman askerlerini öldür, TvT ve turuncu bounty'ler. Bugün ücretsiz sunucular arası teleport var.",
    6: "Hazırlık pazar: radarı yarına sakla (Gün 1 Araç), fuel yükle ve bileşen sandıklarını açma.",
 },
 'ru': {
    0: "VS День 1 (Техника): открывайте ящики компонентов и чипы сегодня, используйте золотые ключи и заберите вчерашний радар.",
    1: "VS День 2 (Здания): завершайте постройки и HQ, используйте ускорители строительства и обновления bounty для оранжевых заданий.",
    2: "VS День 3 (Наука): СЕГОДНЯ тратим значки и ускорители исследований. 4 оранжевые межгородские сделки = 1.2M лёгких очков.",
    3: "VS День 4 (Герои): фрагменты, ядра и книги навыков на топ-5. Внимание: радар сохраните на завтра.",
    4: "VS День 5 (Рост): тренируйте войска, используйте любые ускорители и заберите вчерашний радар.",
    5: "VS День 6 (Бой): убивайте вражеские войска, TvT и оранжевые bounty. Сегодня бесплатный телепорт между серверами.",
    6: "Воскресенье — подготовка: сохраните радар на завтра (День 1 Техника), зарядите топливо и не открывайте ящики компонентов.",
 },
 'de': {
    0: "VS Tag 1 (Fahrzeug): heute Komponententruhen und Chips öffnen, Goldschlüssel nutzen und gestrigen Radar abholen.",
    1: "VS Tag 2 (Gebäude): Bauten und offenes HQ abschließen, Bau-Beschleuniger und Bounty-Refreshes für orange Missionen nutzen.",
    2: "VS Tag 3 (Wissenschaft): HEUTE Abzeichen und Forschungs-Beschleuniger ausgeben. 4 orange Intercity-Trades = 1,2M leichte Punkte.",
    3: "VS Tag 4 (Helden): Fragmente, Kerne und Skillbücher auf die Top 5. Achtung: Radar für morgen aufheben.",
    4: "VS Tag 5 (Wachstum): Truppen ausbilden, beliebige Beschleuniger nutzen und gestrigen Radar abholen.",
    5: "VS Tag 6 (Kampf): feindliche Truppen töten, TvT und orange Bounties. Heute gratis Server-Teleport.",
    6: "Vorbereitungs-Sonntag: Radar für morgen aufheben (Tag 1 Fahrzeug), Fuel laden und Komponententruhen geschlossen lassen.",
 },
 'fr': {
    0: "VS Jour 1 (Véhicule) : ouvrez les coffres de composants et puces aujourd'hui, utilisez les clés dorées et réclamez le radar gardé hier.",
    1: "VS Jour 2 (Bâtiments) : terminez les constructions et le QG en attente, accélérateurs de construction et refresh de bounty pour les missions orange.",
    2: "VS Jour 3 (Science) : AUJOURD'HUI on dépense badges et accélérateurs de recherche. 4 échanges orange intercity = 1,2M de points faciles.",
    3: "VS Jour 4 (Héros) : fragments, noyaux et livres de compétence sur vos 5 principaux. Attention : gardez le radar pour demain.",
    4: "VS Jour 5 (Croissance) : entraînez des troupes, utilisez tout type d'accélérateur et réclamez le radar gardé hier.",
    5: "VS Jour 6 (Combat) : tuez les troupes ennemies, TvT et bounty orange. Téléport inter-serveur gratuit aujourd'hui.",
    6: "Dimanche préparation : gardez le radar pour demain (Jour 1 Véhicule), chargez le fuel et laissez les coffres de composants fermés.",
 },
 'id': {
    0: "VS Hari 1 (Kendaraan): buka peti komponen dan chip hari ini, pakai kunci emas dan klaim radar yang disimpan kemarin.",
    1: "VS Hari 2 (Bangunan): selesaikan konstruksi dan HQ tertunda, pakai speedup bangunan dan refresh bounty untuk misi oranye.",
    2: "VS Hari 3 (Sains): HARI INI pakai badge dan speedup riset. 4 trade oranye intercity = 1,2M poin gampang.",
    3: "VS Hari 4 (Hero): fragmen, core dan buku skill untuk top 5. Catatan: simpan radar untuk besok.",
    4: "VS Hari 5 (Pertumbuhan): latih pasukan, pakai speedup apa pun dan klaim radar yang disimpan kemarin.",
    5: "VS Hari 6 (Tempur): bunuh pasukan musuh, TvT dan bounty oranye. Teleport antar-server gratis hari ini.",
    6: "Minggu persiapan: simpan radar untuk besok (Hari 1 Kendaraan), isi fuel dan biarkan peti komponen tertutup.",
 },
}

# alertas programadas: lang -> {dia_semana -> (hora_desde, hora_hasta, cada_n_horas, mensaje)}
VS_ALERTS = {
    # viernes: recordatorio de escudo cada 2h desde las 08h hasta el reset (~22h)
 'es': {4: (8, 22, 2, "Ojo equipo: coloca escudo ANTES del reset — mañana es Día 6 "
                     "Combate (Enemy Buster). Invasión: tropas fuera en rallies o "
                     "minas, nada de poder en ciudad.")},
 'en': {4: (8, 22, 2, "Heads up team: place shield BEFORE reset — tomorrow is Day 6 "
                     "Combat (Enemy Buster). Invasion: troops out on rallies or "
                     "mines, nothing in city.")},
 'pt': {4: (8, 22, 2, "Atenção equipe: ative escudo ANTES do reset — amanhã é Dia 6 "
                     "Combate (Enemy Buster). Invasão: tropas fora em rallies ou "
                     "minas, nada na cidade.")},
 'vi': {4: (8, 22, 2, "Lưu ý team: bật khiên TRƯỚC reset — ngày mai là Ngày 6 "
                     "Chiến đấu (Enemy Buster). Xâm lược: quân đi rally hoặc mỏ, "
                     "không để trong thành.")},
 'tr': {4: (8, 22, 2, "Dikkat ekip: reset'ten ÖNCE kalkan aç — yarın Gün 6 "
                     "Savaş (Enemy Buster). İstila: askerler rally ya da madende, "
                     "şehirde güç yok.")},
 'ru': {4: (8, 22, 2, "Внимание, команда: поставьте щит ДО ресета — завтра День 6 "
                     "Бой (Enemy Buster). Вторжение: войска в ралли или на шахтах, "
                     "ничего в городе.")},
 'de': {4: (8, 22, 2, "Achtung Team: Schild VOR dem Reset aktivieren — morgen ist "
                     "Tag 6 Kampf (Enemy Buster). Invasion: Truppen raus in "
                     "Rallies oder Minen, nichts in der Stadt.")},
 'fr': {4: (8, 22, 2, "Attention équipe : posez le bouclier AVANT le reset — demain "
                     "c'est Jour 6 Combat (Enemy Buster). Invasion : troupes en "
                     "rallies ou mines, rien en ville.")},
 'id': {4: (8, 22, 2, "Perhatian tim: pasang shield SEBELUM reset — besok Hari 6 "
                     "Tempur (Enemy Buster). Invasi: pasukan di rally atau tambang, "
                     "jangan di kota.")},
}

_NEWS_LABEL = {
    'es': 'Noticia oficial', 'en': 'Official news', 'pt': 'Notícia oficial',
    'vi': 'Tin chính thức', 'tr': 'Resmi haber', 'ru': 'Официальная новость',
    'de': 'Offizielle News', 'fr': 'Annonce officielle', 'id': 'Berita resmi',
}

def _load_config():
    """Config editable en bot/config.json (config_gui.py la edita con UI)."""
    defaults = {
        'llm_enabled': True, 'lms_path': r'~\.lmstudio\bin\lms.exe',
        'llm_model': 'qwen/qwen3.5-9b', 'chat_mode': 'suggest',
        'vs_briefing': True, 'auto_cooldown_sec': 120,
        'chat_rooms': ['alliance', 'r4r5'], 'lang': 'auto',
        'donate_gold_cap': 0, 'heal_speedup': True,
    }
    try:
        p = os.path.join(BASE_DIR, 'config.json')
        cfg = defaults.copy()
        cfg.update(json.load(open(p, encoding='utf-8')))
        # override local con secretos/datos privados — NO se versiona
        lp = os.path.join(BASE_DIR, 'config.local.json')
        if os.path.exists(lp):
            cfg.update(json.load(open(lp, encoding='utf-8')))
        return cfg
    except Exception:
        return defaults


CFG = _load_config()


def _bot_lang():
    """Idioma de los textos fijos (briefings/alertas/noticias).
    'auto' = idioma de Windows (UI); o un codigo de VS_TIPS."""
    l = CFG.get('lang', 'auto')
    if l in VS_TIPS:
        return l
    try:
        import ctypes
        lid = ctypes.windll.kernel32.GetUserDefaultUILanguage() & 0x3FF
        loc = {0x09: 'en', 0x0a: 'es', 0x16: 'pt', 0x2a: 'vi',
               0x1f: 'tr', 0x19: 'ru', 0x07: 'de', 0x0c: 'fr',
               0x21: 'id'}.get(lid, '')
    except Exception:
        loc = ''
    return loc if loc in VS_TIPS else 'en'
LMS = os.path.expanduser(CFG['lms_path'])
LMS_MODEL = CFG['llm_model']

TECH_NAMES_FILE = _data_file('tech_names.json')

def _tech_names():
    """id(str) -> nombre legible de la tech de alianza. Editable sin codigo;
    si aparece un recommendId nuevo el watch lo reporta para nombrarlo."""
    try:
        return json.load(open(TECH_NAMES_FILE, encoding='utf-8'))
    except Exception:
        return {}

def _load_game_knowledge():
    """Conocimiento del juego editable sin tocar codigo (game_knowledge.md)."""
    try:
        p = _data_file('game_knowledge.md')
        return open(p, encoding='utf-8').read()
    except Exception:
        return ''


# ---- retrieval de la KB por secciones ----
# La KB completa (~35KB) en cada prompt haria lento al modelo; se inyectan
# solo las secciones relevantes a la pregunta. Matching por tokens
# normalizados + alias multilingue (el chat habla es/en/de/zh/sr/hu/nl).
_KB_BUDGET = 14000   # chars de secciones por prompt (~3.5K tokens)
_KB_ASCII = str.maketrans('áéíóúüñäöàâçèêëîïôùû', 'aeiouunaoaaceeeiiouu')
_KB_STOP = frozenset((
    'que','como','cual','cuando','donde','quien','para','pero','esto','esta',
    'este','estoy','tiene','tengo','tienen','hay','por','los','las','una',
    'uno','del','con','sin','mas','muy','son','ser','del','eso','esa','ese',
    'the','what','how','when','where','who','why','can','could','should',
    'does','is','are','was','were','have','has','had','you','your','and',
    'for','with','not','but','all','any','get','use','ich','wie','was','wo',
    'wann','wer','warum','kann','kannst','der','die','das','und','ist','ein',
    'eine','fur','mit','nicht','auch','man','hoe','wat','waar','wanneer',
    'wie','waarom','kan','een','het','de','voor','met','niet','ook','ik',
    'mijn','je','om','te','op','in','van','aan','beste','best'))
# alias -> token canonico ES (existen como palabra o dentro del texto de la
# seccion). CJK se detecta por substring directo sobre el texto normalizado.
_KB_ALIAS = {
    'shield':'escudo','schild':'escudo','bubble':'escudo','burbuja':'escudo',
    '盾':'escudo','hero':'heroes','heroe':'heroes','held':'heroes','英雄':'heroes',
    'gear':'equipo','equipment':'equipo','ausrustung':'equipo','装备':'equipo',
    'plugin':'plug','plugins':'plug','插件':'plug',
    'tank':'tanque','panzer':'tvt','tvt':'tvt',
    'gather':'recoleccion','gathering':'recoleccion','recoger':'recoleccion',
    'farm':'farm','granja':'farm','农场':'farm',
    'steel':'acero','stahl':'acero','钢':'acero',
    'diamond':'diamantes','diamanten':'diamantes','gems':'diamantes',
    'gemas':'diamantes','钻石':'diamantes',
    'refugee':'refugiados','refugio':'refugiados','难民':'refugiados',
    'recruit':'reclutamiento','reclutar':'reclutamiento',
    'boss':'furylord','fury':'furylord','tyrant':'tyrant','tirano':'tyrant',
    '暴君':'tyrant','canyon':'canyon','capital':'capital','svs':'svs',
    'kvk':'svs','duel':'duel','vs':'duel','arena':'arena','coliseo':'arena',
    'bounty':'bounty','recompensa':'bounty','radar':'radar','雷达':'radar',
    'hospital':'hospital','herido':'hospital','heridos':'hospital',
    'wounded':'hospital','医院':'hospital',
    'troop':'tropas','troops':'tropas','truppen':'tropas','soldier':'tropas',
    'soldado':'tropas','兵':'tropas',
    'speedup':'speedups','acelerador':'speedups','beschleunigung':'speedups',
    'giftcode':'codigos','redeem':'codigos','codigo':'codigos','codigos':'codigos','gift':'codigos','兑换码':'codigos',
    'building':'construccion','build':'construccion','construir':'construccion',
    'edificio':'construccion','bau':'construccion','建筑':'construccion',
    'research':'investigacion','lab':'investigacion','forschung':'investigacion',
    '研究':'investigacion','power':'poder','cp':'poder','macht':'poder',
    'formation':'formaciones','f1':'formaciones','f2':'formaciones',
    'f3':'formaciones','编队':'formaciones','vehicle':'vehiculo',
    'fahrzeug':'vehiculo','载具':'vehiculo','wrench':'llaves',
    'gacha':'gacha','badge':'badges','abzeichen':'badges',
    'fuel':'fuel','combustible':'fuel','energia':'fuel','燃料':'fuel',
    'teleport':'teleport','buster':'buster','传送':'teleport',
    'trade':'trade','hub':'hub','truck':'trucks','camion':'trucks',
    'wings':'wings','dawn':'wings','blood':'blood','rose':'rose',
    'guard':'guard','order':'order','queenie':'queenie','amber':'amber',
    'sophia':'sophia','katrin':'katrina','siege':'siege','zombie':'zombie',
    'lurks':'danger','mines':'minas','mina':'minas','minas':'minas',
    'war':'pvp','guerra':'pvp','attack':'pvp','atacar':'pvp','krieg':'pvp',
    'shop':'tienda','laden':'tienda','merit':'merit','glory':'glory',
    'vip':'vip','help':'ayuda','ayuda':'ayuda','hilfe':'ayuda','帮助':'ayuda',
    'chest':'cofres','cofre':'cofres','kiste':'cofres','box':'cofres',
    'season':'season','temporada':'season','hall':'hall','honor':'hall',
    'club':'club','ticket':'tickets','warehouse':'warehouse','nap':'nap',
    'almacen':'warehouse','furylord':'furylord','preparedness':'preparedness',
    'plunder':'plunder','star':'star','escolta':'escolta','escort':'escolta',
    # frances + nombres de heroes frecuentes + links/tiempos
    'bouclier':'escudo','heros':'heroes','equipe':'formaciones',
    'equipes':'formaciones','troupes':'tropas','ressources':'recoleccion',
    'carburant':'fuel','hopital':'hospital','blesses':'hospital',
    'soin':'hospital','soigner':'hospital','recherche':'investigacion',
    'recherches':'investigacion','reconnaissance':'investigacion',
    'recognition':'investigacion','tech':'investigacion',
    'tecnologia':'investigacion','technology':'investigacion',
    'duree':'investigacion','durees':'investigacion','duration':'investigacion',
    'duracion':'investigacion','cout':'investigacion','cost':'investigacion',
    'badges':'badges','lien':'enlaces','liens':'enlaces','link':'enlaces',
    'links':'enlaces','enlace':'enlaces','enlaces':'enlaces',
    'guide':'enlaces','guides':'enlaces','guia':'enlaces','guias':'enlaces',
    'batiment':'construccion','construire':'construccion','puissance':'poder',
    'coffre':'cofres','coffres':'cofres','guerre':'pvp',
    'bella':'heroes','licia':'heroes','alma':'heroes','liliana':'heroes',
    'harleyena':'heroes','dodemeki':'heroes','nyx':'heroes','scarlett':'heroes',
    'amelia':'heroes','laura':'heroes','chinatsu':'heroes','vivian':'heroes',
    'hq':'hq','t10':'tropas','t9':'tropas','t8':'tropas',
}

def _kb_tokens(text):
    """Tokens normalizados del texto + expansion por alias multilingue."""
    t = (text or '').lower().translate(_KB_ASCII)
    toks = set()
    for w in _re.findall(r'[a-z0-9]+', t):
        if len(w) >= 3 and w not in _KB_STOP:
            toks.add(w)
        a = _KB_ALIAS.get(w)
        if a:
            toks.add(a)
    # substring para CJK y aliases largos (no tokenizables por [a-z0-9])
    for k, v in _KB_ALIAS.items():
        if len(k) >= 4 and k in t:
            toks.add(v)
    return toks


def _kb_has_topic(kb, question):
    """True solo si la PREGUNTA misma contiene al menos un termino real
    del juego (alias, patron KB, titulo de seccion o termino del glosario).
    Evita que el chatbot se meta en charlas sociales ('estas ahi?',
    'how do you feel', 'Baby Kim?')."""
    t = (question or '').lower()
    for pat, _ in KB:
        if _re.search(pat, t):
            return True
    q = _kb_tokens(question)
    if not q:
        return False
    # 1. cualquier alias/valor de dominio conocido
    domain = set(_KB_ALIAS.keys()) | set(_KB_ALIAS.values())
    if q & domain:
        return True
    # 2. terminos definidos en el glosario ('- Termino: ...') o titulos '## '
    kb_domain = set()
    for line in (kb or '').splitlines():
        if line.startswith('## '):
            kb_domain |= _kb_tokens(line[3:])
        elif line.startswith('- ') and ':' in line[:45]:
            kb_domain |= _kb_tokens(line[2:].split(':', 1)[0])
    # excluir palabras demasiado genericas de titulos
    kb_domain -= {'como', 'que', 'mas', 'dia', 'dias', 'semanal', 'semanales',
                  'diario', 'diaria', 'detalle', 'general', 'orden', 'caza',
                  'segun', 'terminos', 'preguntas', 'responden', 'directo',
                  'oculto', 'oficiales', 'enlaces', 'miscelanea'}
    return bool(q & kb_domain)

def _kb_select(kb, question, context=None, budget=_KB_BUDGET):
    """Devuelve el header + las secciones '## ' que matchean la pregunta
    (titulo pesa x4) hasta el budget. KB chica = devuelve entera."""
    if len(kb) <= budget:
        return kb
    parts = _re.split(r'(?m)^(?=## )', kb)
    head, sections = parts[0], parts[1:]
    q = _kb_tokens(question)
    if context:
        q |= _kb_tokens(' '.join(t for _, t in list(context)[-4:]))
    scored = []
    for i, sec in enumerate(sections):
        tt = _kb_tokens(sec.split('\n', 1)[0])
        st = _kb_tokens(sec)
        sc = sum(4 for w in q if w in tt) + sum(1 for w in q if w in st)
        if sc:
            scored.append((sc, i, sec))
    scored.sort(key=lambda x: (-x[0], x[1]))
    out = head
    picked = []
    for sc, i, sec in scored:
        if len(out) + len(sec) > budget:
            continue
        out += sec
        picked.append(sec.split('\n', 1)[0].lstrip('# ').strip()[:30])
    print('[kb] secciones: %s' % (', '.join(picked) or 'ninguna'),
          flush=True)
    return out


# ---- Noticias oficiales (last-z.com news center) ----
# El sitio es SPA pero el feed es JSON plano — mismo endpoint que usa la web.
NEWS_URL = 'https://store.last-z.com/getsite_new.php'

def _news_fetch(article_id=None, timeout=15):
    """GET del feed oficial. Sin id = lista; con id = detalle del articulo."""
    try:
        q = {'lang': _bot_lang()}
        if article_id:
            q['id'] = article_id
        url = NEWS_URL + '?' + urllib.parse.urlencode(q)
        req = urllib.request.Request(
            url, headers={'User-Agent': 'Mozilla/5.0'})
        return json.loads(urllib.request.urlopen(req, timeout=timeout).read())
    except Exception:
        return None

def _news_message(item, detail):
    """Texto a postear para una noticia nueva. Los posts de codigo
    destacan el gift code + caducidad; el resto va con titulo."""
    title = (item.get('title') or '').strip()
    content = ((detail or {}).get('content') or '')
    m = _re.search(r'c[oó]digo\s*:\s*([A-Za-z0-9]+)', content, _re.I)
    if m:
        msg = 'Gift code: %s — last-z.com/giftCenter' % m.group(1)
        exp = _re.search(r'-\s*(\d{1,2} de \w+)', content)
        if exp:
            msg += ' (exp %s)' % exp.group(1)
        return msg[:300]
    first = content.split('\n')[0].strip() if content else ''
    msg = '%s: %s' % (_NEWS_LABEL.get(_bot_lang(), 'Official news'),
                      title)
    if first and first.lower() != title.lower():
        msg += ' — %s' % first
    return msg[:300]


LLM_SYSTEM_PRE = (
    "Eres un jugador veterano de Last Z: Survival Shooter en una alianza. "
    "Respondes preguntas del chat de alianza como un colega, NO como un asistente. "
    "REGLAS: maximo 1-2 frases cortas, mismo idioma de la pregunta, tono casual de jugador. "
    "Sin emojis excesivos, sin 'como IA', sin disclaimers. "
    "NUNCA te presentes ni digas un nombre (eres un colega mas, punto). "
    "Se te da el chat reciente como contexto: responde coherente con la "
    "conversacion en curso; si la pregunta ya fue respondida por otro, NO_RESPONDER. "
    "Si preguntan QUE ESTA PASANDO ahora (algo no funciona, no se puede, bug, "
    "evento en curso), responde solo con lo que el contexto ya explico; si nadie "
    "lo explico aun, NO_RESPONDER — nunca inventes la causa. "
    "SOLO respondes usando el CONOCIMIENTO DEL JUEGO de abajo — se neutral: "
    "si la respuesta no esta ahi, si el tema no es del juego, o si es "
    "politica/controversia/fuera de contexto, responde exactamente: NO_RESPONDER\n"
    "CONOCIMIENTO DEL JUEGO:\n"
)
LLM_SYSTEM_POST = (
    "\nRECUERDA: badges solo MIERCOLES (Duel dia3), speedups entrenar solo "
    "VIERNES (dia5), speedups construir solo MARTES (dia2), vehiculo solo "
    "LUNES (dia1), heroes solo JUEVES (dia4), combate SABADO (dia6). "
    "RESPONDE EN EL MISMO IDIOMA DE LA PREGUNTA."
)


def _detect_lang(text):
    """Heuristica ligera para el hint de idioma al LLM (la alianza habla
    es/en/fr/de/ru/vi/ko/zh/ja/sr/hu/nl). Ancla el idioma de respuesta."""
    if _re.search(r'[\uac00-\ud7af]', text):
        return 'coreano'
    if _re.search(r'[\u3040-\u30ff]', text):
        return 'japones'
    if _re.search(r'[\u4e00-\u9fff]', text):
        return 'chino'
    if _re.search(r'[\u0400-\u04ff]', text):
        return 'ruso'
    if _re.search(r'[ăâđêôơưạảấầẩẫậắằẳẵặẹẻẽếềểễệỉịọỏốồổỗộớờởỡợụủũứừửữựỳỵỷỹ]', text.lower()):
        return 'vietnamita'
    t = ' %s ' % text.lower()
    if _re.search(r'[šđčćž]|\b(da li|neko|hvala|nije|sta|sve|mogu|tako)\b', t):
        return 'serbio/croata'
    if _re.search(r'[őű]|\b(nem|reggel|tudok|miert|tortent|ejszaka)\b', t):
        return 'hungaro'
    if len(_re.findall(
            r'\b(ik|het|niet|voor|mijn|jij|hoe|waarom|welke|werkt|kun|krijg|zijn)\b',
            t)) >= 2:
        return 'holandes'
    if (_re.search(r"\b(c'est|qu'est|quelqu'un|qu'on|pourquoi|comment|combien|semaine|prochaine|vous|equipes?|merci|bonjour)\b", t)
            or len(_re.findall(
                r'\b(pour|le|la|les|des|une|avec|dans|sur|qui|veux|vrai|est|pas|nos)\b',
                t)) >= 2):
        return 'frances'
    if (_re.search(r'[äöüß]', t)
            or len(_re.findall(
                r'\b(ich|wie|was|wann|warum|kann|kannst|nicht|auch|der|die|das|und|ist|euch|wir)\b',
                t)) >= 2):
        return 'aleman'
    if _re.search(r"\b(the|what|how|when|where|who|why|can|can't|anyone|you|you're|are|will|does|should|join|this|that)\b", t):
        return 'ingles'
    return 'espanol'


def llm_answer(text, sender, context=None, timeout=60):
    """Consulta el LLM local (LM Studio via lms CLI). None si inseguro/error."""
    ctx = ''
    if context:
        lines = ['%s: %s' % (s, t) for s, t in list(context)[-10:]]
        ctx = 'Chat reciente:\n%s\n\n' % '\n'.join(lines)
    lang = _detect_lang(text)
    prompt = ('%s%s pregunta: %s\nRESPONDE EN %s.'
              % (ctx, sender, text, lang.upper()))
    # el conocimiento se lee FRESCO por llamada: editar game_knowledge.md
    # no requiere reiniciar el watch; solo las secciones relevantes a la
    # pregunta entran al prompt (KB completa > budget haria lento al modelo)
    system = (LLM_SYSTEM_PRE
              + _kb_select(_load_game_knowledge(), text, context)
              + LLM_SYSTEM_POST)
    try:
        p = subprocess.run(
            [LMS, 'chat', LMS_MODEL, '-s', system, '-p', prompt,
             '--reasoning', 'off', '-y'],
            capture_output=True, text=True, timeout=timeout,
            encoding='utf-8', errors='replace', **_NO_WIN)
        out = (p.stdout or '').strip()
    except Exception as e:
        print('[llm] error: %s' % e, flush=True)
        return None
    if not out or _re.search(r'no[\s_]?respond', out.lower()):
        print('[llm] NO_RESPONDER: "%s"' % text[:60], flush=True)
        return None
    # limpiar: ANSI escapes del CLI, think-tags, comillas envolventes
    out = _re.sub(r'\x1b\[[0-9;?]*[a-zA-Z]', '', out)
    out = _re.sub(r'<think>.*?</think>', '', out, flags=_re.S).strip()
    out = out.strip('"`\' ')
    out = _re.sub(r'\s+', ' ', out)
    if not out or len(out) < 5 or len(out) > 350:
        print('[llm] len=%d rechazada: "%s" -> "%s"'
              % (len(out), text[:40], out[:60]), flush=True)
        return None
    # seguridad: nunca repetir datos sensibles ni marcar como bot
    if any(b in out.lower() for b in ('soy un bot', 'como ia', 'soy una ia', 'no soy humano')):
        print('[llm] auto-delatada: "%s"' % out[:60], flush=True)
        return None
    return out


# Marcadores de "reporte de problema" (cualquier idioma del chat): si el
# mensaje dice que algo no funciona/no se puede, el KB fijo no aplica —
# la respuesta correcta depende del momento, la decide el LLM con contexto.
_PROBLEM = _re.compile(
    r"(no funciona|no puedo|not work|doesn.?t work|can.?t |cannot|"
    r"ne radi|nije|nem |bug|falla|error|roto|broken|blocad)")

def responder(text, sender, context=None, force=False):
    """Devuelve respuesta si el mensaje es una pregunta clara del dominio; else None."""
    t = text.lower().strip()
    # un "?" suelto o mensaje de 1-2 palabras sin contexto -> silencio
    if len(t) < 4 or _re.match(r'^[?\W_]+$', t):
        return None
    # solo responder a preguntas, pedidos de ayuda/enlace o menciones directas
    is_q = (force or '?' in text or t.startswith((
        'como', 'que ', 'quien', 'donde', 'cuando', 'alguien', 'hay algun',
        'se puede', 'saben', 'existe',
        'how', 'what', 'who', 'where', 'when', 'anyone', 'anybody',
        'does anyone', 'is there', 'can someone',
        'comment', 'pourquoi', 'quand', 'combien', "c'est vrai", 'est-ce',
        'est ce', "quelqu'un", 'quelquun', 'qui a', 'qui sait',
        'ou ', 'où ', 'y a ', 'je cherche',
        'wie', 'was', 'wann', 'warum', 'hat jemand', 'gibt es', 'wo finde'))
        or bool(_re.search(
            r"\b(alguien sabe|alguien tiene|no encuentro|can'?t find|"
            r"anyone know|anyone have|does anyone|quelqu'?un a|"
            r"quelqu'?un sait|je trouve pas|pas trouv[eé]|mais pas les)\b",
            t)))
    if not is_q:
        return None
    # gate de dominio: no meterse en charlas sociales ('estas ahi?',
    # 'how do you feel kae', 'Baby Kim?') cuando la pregunta no menciona
    # ningun tema real del juego (salvo prueba explicita !bot).
    if not force and not _kb_has_topic(_load_game_knowledge(), text):
        return None
    # preguntas de termino ("que es X", "whats X", "was ist X", "c'est quoi X")
    # -> glosario via LLM primero: el KB da consejos genericos, no definiciones.
    is_term = bool(_re.search(
        r"(que es|que son|que significa|significa|whats|what is|what s|"
        r"what are|was ist|c'est quoi|qu'est-ce que|sta je|mi az)", t))
    llm_tried = False
    if is_term and CFG.get('llm_enabled', True):
        llm_tried = True
        ans = llm_answer(text, sender, context=context)
        if ans:
            return ans
    problema = bool(_PROBLEM.search(t))
    lang = _detect_lang(text)
    for pat, ans in KB:
        # KB es texto fijo en espanol: solo sirve si la pregunta es en es
        if _re.search(pat, t) and not problema and lang == 'espanol':
            return ans
    if not CFG.get('llm_enabled', True) or llm_tried:
        return None
    return llm_answer(text, sender, context=context)


def _sessions(events, t_end):
    """Reconstruye sesiones (ini,fin) por nombre a partir de eventos.
    'base'/'conecto' abren, 'desconecto' cierra; abierta = hasta t_end."""
    ev_by = collections.defaultdict(list)
    for e in events:
        ts = datetime.datetime.fromisoformat(e['ts'])
        ev_by[e['nombre']].append((ts, e['evento']))
    ses = {}
    for name, evs in ev_by.items():
        evs.sort()
        open_t = None
        for ts, ev in evs:
            if ev in ('conecto', 'base'):
                open_t = open_t or ts
            elif ev == 'desconecto' and open_t:
                ses.setdefault(name, []).append((open_t, ts))
                open_t = None
        if open_t:
            ses.setdefault(name, []).append((open_t, t_end))
    return ses


def _overlap_min(a, b):
    """Minutos de solapamiento entre dos listas de sesiones."""
    total = 0.0
    for s1 in a:
        for s2 in b:
            lo, hi = max(s1[0], s2[0]), min(s1[1], s2[1])
            if hi > lo:
                total += (hi - lo).total_seconds() / 60
    return total


def presencia_report():
    """Analiza presencia_log.csv: horas, dia×franja, solapamiento con Tr3w0L."""
    log = os.path.join(_RANK_DIR, 'presencia_log.csv')
    if not os.path.exists(log):
        print('sin datos aun — deja el watch corriendo un rato')
        return
    events = list(csv.DictReader(open(log, encoding='utf-8-sig')))
    t_end = max(datetime.datetime.fromisoformat(e['ts']) for e in events)
    now = datetime.datetime.now()
    if now > t_end:
        t_end = now  # sesiones abiertas cuentan hasta ahora

    con_h = collections.Counter()
    wd = collections.Counter()   # (dia_semana, franja 0-3)
    for e in events:
        if e['evento'] != 'conecto':
            continue
        ts = datetime.datetime.fromisoformat(e['ts'])
        con_h[ts.hour] += 1
        wd[(ts.weekday(), ts.hour // 6)] += 1

    print('=== conexiones por hora (%d eventos) ===' % len(events))
    mx = max(con_h.values()) if con_h else 1
    for h in range(24):
        n = con_h.get(h, 0)
        print('  %02d:00  %s %d' % (h, '#' * (n * 40 // mx), n))

    dias = ['Lun', 'Mar', 'Mie', 'Jue', 'Vie', 'Sab', 'Dom']
    franjas = ['00-06', '06-12', '12-18', '18-24']
    print('\n=== conexiones por dia x franja ===')
    print('        ' + '  '.join('%5s' % f for f in franjas))
    for d in range(7):
        print('  %s   ' % dias[d] + '  '.join('%5d' % wd.get((d, f), 0)
                                             for f in range(4)))

    ses = _sessions(events, t_end)
    me = 'Tr3w0L'
    try:
        st = json.load(open(os.path.join(_RANK_DIR, '.watch_state.json'),
                            encoding='utf-8'))
        nm = str(st.get('me') or '').split('|')[0].strip()
        if nm and nm != '?':
            me = nm
    except Exception:
        pass
    my_ses = ses.get(me, [])
    my_min = sum((b - a).total_seconds() / 60 for a, b in my_ses)
    print('\n=== solapamiento con %s (%.0f min online registrados) ==='
          % (me, my_min))
    ov = []
    for name, s in ses.items():
        if name == me:
            continue
        mins = _overlap_min(my_ses, s)
        if mins > 0:
            ov.append((name, mins, mins * 100 / my_min if my_min else 0))
    for name, mins, pct in sorted(ov, key=lambda x: -x[1])[:20]:
        print('  %-20s %6.0f min  %4.0f%% de tu tiempo online'
              % (name, mins, pct))

    print('\n=== por usuario (sesiones / min online / horas tipicas) ===')
    uinfo = collections.defaultdict(lambda: {'con': [], 'min': 0})
    for e in events:
        if e['evento'] == 'conecto':
            uinfo[e['nombre']]['con'].append(
                datetime.datetime.fromisoformat(e['ts']))
    for name, s in ses.items():
        uinfo[name]['min'] = sum((b - a).total_seconds() / 60 for a, b in s)
    for name, u in sorted(uinfo.items(), key=lambda kv: -kv[1]['min']):
        horas = collections.Counter(t.hour for t in u['con']).most_common(3)
        hs = ','.join('%dh(x%d)' % (h, c) for h, c in horas) or '-'
        print('  %-20s %3d sesiones %6.0f min  %s'
              % (name, len(u['con']), u['min'], hs))


GAME_API_DOC = _data_file('game_api.md')

DO_SYSTEM = (
    "Eres un experto escribiendo Lua para automatizar Last Z: Survival Shooter. "
    "Generas UN chunk Lua 5.3 que se ejecuta en el hilo principal del juego.\n"
    "REGLAS DURAS:\n"
    "- Output = SOLO codigo lua, sin markdown, sin ```, sin explicacion.\n"
    "- El chunk DEBE terminar en `return <string>` A NIVEL SUPERIOR del chunk.\n"
    "- PATRON OBLIGATORIO:\n"
    "  local ok,res = pcall(function()\n"
    "    -- ... tu codigo, returns internos con texto ...\n"
    "    return 'descripcion del resultado'\n"
    "  end)\n"
    "  return tostring(res)\n"
    "- No uses loadstring ni File.WriteAllText.\n"
    "- El resultado final debe ser un STRING legible para un jugador\n"
    "  (ej '3 ayudas pendientes, 0 correos') — NUNCA una tabla, objeto\n"
    "  ni direccion de memoria (table: 0x..., function: ...).\n"
    "- Solo usa campos que esten documentados abajo — no inventes nombres.\n"
    "- Si no puedes hacerlo seguro con la API documentada, responde exactamente: NO_PUEDO\n\n"
    "API DEL JUEGO:\n"
)


def llm_do(agent, instruction, timeout=60):
    """El LLM genera un chunk lua desde game_api.md; lo ejecuta; 1 reintento
    alimentando el error. Devuelve (codigo, resultado)."""
    api = open(GAME_API_DOC, encoding='utf-8').read()
    def _gen(extra=''):
        prompt = '%sTarea del jugador: %s' % (extra, instruction)
        p = subprocess.run(
            [LMS, 'chat', LMS_MODEL, '-s', DO_SYSTEM + api, '-p', prompt,
             '--reasoning', 'off', '-y'],
            capture_output=True, text=True, timeout=timeout,
            encoding='utf-8', errors='replace', **_NO_WIN)
        out = _re.sub(r'\x1b\[[0-9;?]*[a-zA-Z]', '', p.stdout or '').strip()
        out = _re.sub(r'^```(?:lua)?\s*', '', out)
        out = _re.sub(r'\s*```$', '', out).strip()
        return out
    def _rechazo(c):
        return not c or _re.match(r'^NO_PUEDO[\s.]*$', c) is not None
    code = _gen()
    if _rechazo(code):
        return code, 'el modelo no pudo'
    def _malo(res):
        return (res.startswith('ERR')
                or _re.match(r'^(table|function|userdata|thread):', res or ''))
    r = agent.exec(code, timeout=30)
    if _malo(r):
        code2 = _gen('El intento anterior fallo con: %s\nCodigo anterior:\n%s\nCorrige. '
                     % (r[:200], code[:500]))
        if not _rechazo(code2):
            r2 = agent.exec(code2, timeout=30)
            if not r2.startswith('ERR'):
                return code2, r2
        return code, r
    return code, r


def _lua_literal(v):
    if isinstance(v, bool):
        return 'true' if v else 'false'
    if isinstance(v, (int, float)):
        return repr(v)
    return "'%s'" % str(v).replace("'", "\\'")


def main():
    agent = LastZAgent()
    agent.attach()
    args = sys.argv[1:]
    cmd = args[0] if args else 'test'

    if cmd == 'install':
        agent.script.post({'type': 'cmd', 'code': '__install'})
        agent.ensure_installed()
        return

    if not agent.ensure_installed():
        print('ERR listener no instalado — reintenta con: python -u lastz_agent.py install')
        return

    if cmd == 'test':
        print(agent.exec('return "puente ok"'))
    elif cmd == 'status':
        print(agent.exec(LUA_STATUS))
    elif cmd == 'helpall':
        agent._request_help_list()
        print(agent.exec(LUA_HELPALL))
    elif cmd == 'donate':
        agent.donate_all()
    elif cmd == 'mail':
        agent.mail_claim()
    elif cmd == 'radar':
        print(agent.exec(LUA_RADAR_CLAIM))
    elif cmd == 'gift':
        agent.send('AllianceGiftList')
        time.sleep(2)
        print(agent.send('AllianceReceiveAllGift'))
    elif cmd == 'heal':
        print(agent.exec(agent._su_lua(LUA_HEAL)))
    elif cmd == 'daily':
        agent.daily()
    elif cmd == 'send':
        print(agent.send(args[1], *(args[2:] or ())))
    elif cmd == 'chat':
        room = args[1] if len(args) > 1 and args[1] in LastZAgent.ROOMS else 'alliance'
        n = int(args[2]) if len(args) > 2 else (int(args[1]) if len(args) > 1 and args[1].isdigit() else 10)
        print(agent.chat_read(n, room))
    elif cmd == 'say':
        room = 'alliance'
        if len(args) > 1 and args[1] in LastZAgent.ROOMS:
            room = args[1]
            args = [args[0]] + args[2:]
        print(agent.chat_send(' '.join(args[1:]), room))
    elif cmd == 'chatbot':
        agent.chatbot(auto='--auto' in args, interval=15)
    elif cmd == 'news':
        d = _news_fetch()
        if not d:
            print('ERR feed no responde')
        else:
            items = (d.get('latest_content') or []) + \
                (d.get('version_announce') or [])
            for it in items[:10]:
                print('%s | %s' % (it.get('createTime', '')[:10],
                                   it.get('title')))
            if '--msg' in args and items:
                it = items[0]
                print('--- mensaje que postearia ---')
                print(_news_message(it, _news_fetch(it['id'])))
    elif cmd == 'announce':
        print(agent.announce(' '.join(args[1:])))
    elif cmd == 'vote':
        # vote "pregunta" "opt1;opt2;..." [duracion] — votacion nativa
        # del tablon (wire real capturado: update.alliance.vote)
        q = args[1] if len(args) > 1 else ''
        opts = [o.strip() for o in (args[2] if len(args) > 2 else 'Si;No').split(';') if o.strip()]
        dur = args[3] if len(args) > 3 else '2'
        lua_opts = '{' + ','.join(
            "{type=0,input='%s'}" % o.replace("'", ' ') for o in opts) + '}'
        print(agent.exec(
            "local ok,e=pcall(SFSNetwork.SendMessage,'update.alliance.vote',"
            "'%s',1,%s,1,%s,false) return tostring(ok)..' '..tostring(e)"
            % (q.replace("'", ' '), lua_opts, dur)))
    elif cmd == 'watch':
        iv = int(args[1]) if len(args) > 1 and args[1].isdigit() else 45
        chat = 'auto' if '--auto' in args else ('off' if '--nochat' in args else 'suggest')
        agent.watch(interval=iv, chat=chat)
    elif cmd == 'exec':
        print(agent.exec(' '.join(args[1:]), timeout=30))
    elif cmd == 'rank':
        agent.rank_export(args[1] if len(args) > 1 else None)
    elif cmd == 'presencia':
        presencia_report()
    elif cmd == 'do':
        code, res = llm_do(agent, ' '.join(args[1:]))
        print('--- codigo generado ---')
        print(code)
        print('--- resultado ---')
        print(res)
    elif cmd == 'serve':
        print('[agente] modo serve — envia lua por stdin', flush=True)
        for line in sys.stdin:
            code = line.rstrip('\n')
            if code.strip():
                print(agent.exec(code), flush=True)
    else:
        print(__doc__)


if __name__ == '__main__':
    main()
