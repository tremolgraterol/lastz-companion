"""lua_scripts.py — Payloads Lua puros inyectados en el cliente del juego.

Solo constantes de texto Lua (sin dependencias ni side-effects).
"""

# ---- snippets Lua ----
LUA_STATUS = r"""
local mdm = DataCenter.MailDataManager
local sci = DataCenter.AllianceScienceDataManager
local pend = 0
local n = 0
for uid,m in pairs((mdm and mdm.mailList) or {}) do
  n = n + 1
  if m.rewardStatus == 0 then pend = pend + 1 end
end
local okR, rCnt = pcall(function() return sci:GetResDonateRestCount() end)
local rest = (okR and tonumber(rCnt)) or tonumber(sci.useNum) or 0
local t = (sci.alScienceList or {})[sci.recommendId] or {}
return string.format('donaciones_restantes=%d/%s (cache=%s) | pro=%s/%s | mails=%d pend=%d | recommend=%s',
  rest, tostring(sci.maxNum), tostring(sci.useNum),
  tostring(t.currentPro), tostring(t.needPro), n, pend, tostring(sci.recommendId))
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
local tid = sci.recommendId
local okC, canD = pcall(function() return tid and sci:CanDonateScience(tid) end)
if not (okC and canD) then
  for id, _ in pairs(sci.alScienceList or {}) do
    local ok2, c2 = pcall(function() return sci:CanDonateScience(id) end)
    if ok2 and c2 then tid = id break end
  end
end
local t = (tid and (sci.alScienceList or {})[tid]) or {}
local pct = tonumber(t.needPro) and tonumber(t.needPro) > 0
  and math.floor(tonumber(t.currentPro or 0) / tonumber(t.needPro) * 100) or 0
local okR, rCnt = pcall(function() return sci:GetResDonateRestCount() end)
local rest = (okR and tonumber(rCnt)) or tonumber(sci.useNum) or 0
if rest > 0 and tid then
  if (tonumber(sci.useNum) or 0) <= 0 then
    pcall(SFSNetwork.SendMessage, MsgDefines.AlScienceNumFresh, tonumber(tid))
  end
  SFSNetwork.SendMessage(MsgDefines.AlScienceDonate, tid)
  return string.format('donada tech=%s (%d%%) restantes=%d',
    tostring(tid), pct, rest)
end
-- gratis agotadas: con oro hasta el tope diario
-- useGoldNum cuenta DONACIONES (999999999->...); diamantes = count*goldNum
local coste = tonumber(t.goldNum) or 4
local usadas = tonumber(sci.maxGoldNum) - tonumber(sci.useGoldNum)
local gastado = usadas * coste
if not tid or gold_cap <= 0 or gastado + coste > gold_cap then
  return string.format('agotado (oro hoy=%d/%d)', gastado, gold_cap)
end
SFSNetwork.SendMessage('al.science.donate.gold', tid)
return string.format('donada-oro tech=%s (%d%%) oro=%d/%d',
  tostring(tid), pct, gastado + coste, gold_cap)
"""

# Ciclo de claims CONSOLIDADO — un solo exec devuelve 'k=v;k=v'.
# Misma logica que los bloques sueltos (verificados); Python imprime
# solo los cambios notables. ~7 round-trips -> 1 por ciclo.
LUA_WATCH_CLAIMS = r"""
local out = {}
local function emit(k,v) out[#out+1] = k..'='..tostring(v) end
local quiet = QUIET_PLACEHOLDER
-- 1. ayuda a aliados (solo si hay pendientes y el usuario no esta en panel)
local hm = DataCenter.AllianceHelpDataManager
local hmt = getmetatable(hm).__index
local ids = {}
if not quiet then
  for k,e in pairs(hm.otherHelpInfoList or {}) do
    local hid = e.helpId
    if hid and not (_G.__helped_ids or {})[tostring(hid)] then
      _G.__helped_ids = _G.__helped_ids or {}
      _G.__helped_ids[tostring(hid)] = true
      ids[#ids+1] = hid
    end
  end
  local hnum = tonumber(hm.helpNum) or 0
  if #ids > 0 or hnum > 0 then
    pcall(hmt.OnHelpAll, hm)
    -- wire real del boton 'manito' (capturado por sniffer): un solo mensaje
    -- ayuda a TODOS los pendientes con timestamp del servidor como watermark
    local nowMs = (_G.__srv_now_ms and _G.__srv_now_ms()) or (os.time() * 1000)
    pcall(SFSNetwork.SendMessage, 'al.help.all', nowMs)
    for _,hid in ipairs(ids) do
      pcall(SFSNetwork.SendMessage, MsgDefines.AllianceRenderHelp, hid)
    end
  end
end
emit('help', #ids)
emit('evh', tonumber(_G.__evh_count) or 0)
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
  -- p.power es el poder general en tiempo real (building+science+army+hero+tank);
  -- fallback al cache de allianceMembers o armyPower solo si p.power falta.
  local pw = tonumber(p.power) or 0
  if pw <= 0 then
    pw = tonumber(p.armyPower) or 0
    pcall(function()
      for uid, m in pairs(
          DataCenter.AllianceMemberDataManager.allianceMembers or {}) do
        if m.name == p.name and tonumber(m.power) then
          pw = tonumber(m.power) break
        end
      end
    end)
  end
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
-- 2..5e: acciones de red/recompensa (se posponen en modo silencioso si el
-- jugador tiene un panel interactivo abierto — ej. Tirano/Rallies — para no
-- abrir popups ni provocar refrescos/saltos de scroll).
local rm = DataCenter.RadarCenterDataManager
local etm = DataCenter.DetectEventTemplateManager
if not quiet then
-- 2. donacion tech (gratis -> oro con tope)
-- OJO: sci.useNum queda congelado en 0 al vaciarse y NO se auto-incrementa
-- sin abrir el panel; GetResDonateRestCount() calcula los usos reales con
-- tiempo de servidor + timePoint/refreshTimeBlock, y AlScienceNumFresh(tid)
-- sincroniza sci.useNum/timePoint desde el server.
local sci = DataCenter.AllianceScienceDataManager
local gold_cap = GOLD_CAP_PLACEHOLDER
local tid = sci.recommendId
local okC, canD = pcall(function() return tid and sci:CanDonateScience(tid) end)
if not (okC and canD) then
  for id, _ in pairs(sci.alScienceList or {}) do
    local ok2, c2 = pcall(function() return sci:CanDonateScience(id) end)
    if ok2 and c2 then tid = id break end
  end
end
local t = (tid and (sci.alScienceList or {})[tid]) or {}
local pct = tonumber(t.needPro) and tonumber(t.needPro) > 0
  and math.floor(tonumber(t.currentPro or 0) / tonumber(t.needPro) * 100) or 0
local okR, rCnt = pcall(function() return sci:GetResDonateRestCount() end)
local rest = (okR and tonumber(rCnt)) or tonumber(sci.useNum) or 0
local tpNow = tonumber(sci.timePoint) or 0
if rest > 0 and tid then
  local nowS = os.time()
  local sameStuck = (_G.__don_tp == tpNow and _G.__don_rest == rest
                     and (nowS - (_G.__don_ts or 0)) < 300)
  if not sameStuck then
    _G.__don_tp = tpNow
    _G.__don_rest = rest
    _G.__don_ts = nowS
    if (tonumber(sci.useNum) or 0) <= 0 then
      pcall(SFSNetwork.SendMessage, MsgDefines.AlScienceNumFresh, tonumber(tid))
    end
    -- vacia TODOS los usos disponibles (1 send por uso — verificado)
    local nd = 0
    for i = 1, rest do
      pcall(SFSNetwork.SendMessage, MsgDefines.AlScienceDonate, tid)
      nd = nd + 1
    end
    emit('donate', string.format('donada x%d tech=%s (%d%%) rest=%d',
      nd, tostring(tid), pct, rest))
  end
else
  -- sin usos: countdown a la proxima recarga (timePoint + block - serverTime)
  local bl = tonumber(sci.refreshTimeBlock) or 0
  local okT, srvNow = pcall(function() return UITimeManager.GetInstance():GetServerTime() end)
  local nowMs = (okT and tonumber(srvNow)) or (os.time() * 1000)
  emit('dnext', math.floor((tpNow + bl - nowMs) / 1000))
  local coste = tonumber(t.goldNum) or 4
  local usadas = tonumber(sci.maxGoldNum) - tonumber(sci.useGoldNum)
  local gastado = usadas * coste
  if tid and gold_cap > 0 and gastado + coste <= gold_cap then
    SFSNetwork.SendMessage('al.science.donate.gold', tid)
    emit('donate', string.format('donada-oro tech=%s (%d%%) oro=%d/%d',
      tostring(tid), pct, gastado + coste, gold_cap))
  end
end
emit('tech', tid or sci.recommendId)
-- 3. radar: reclama terminados + ayudas (type=19)
-- RADAR_SAVE: en dias de guardado (jue->vie, dom->lun del VS) los FINISHED
-- no se reclaman — los puntos del claim cuentan en el tema del dia VS.
local save_radar = RADAR_SAVE_PLACEHOLDER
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
-- 4. correo: solo grupos con no-leidos + cooldown de 10 min si un correo sin
--    recompensa mantiene unreadCount constante.
--    CRITICO: JAMAS iterar la coleccion de correos del grupo en XLua —
--    recorrer ~800 mails congela el main thread de Unity hasta ~21 segundos!
--    g.unreadCount es O(1) (0.00 ms).
local f = DataCenter.MailFacade
local gm = f._groupManager
local gmt = getmetatable(gm).__index
local un = 0
local dirty_gids = {}
local sig_parts = {}
for gid = 1, 18 do
  local ok, g = pcall(gmt.GetGroup, gm, gid)
  if ok and g then
    local gu = tonumber(g.unreadCount) or 0
    if gu > 0 then
      un = un + gu
      dirty_gids[#dirty_gids+1] = gid
      sig_parts[#sig_parts+1] = gid..':'..gu
    end
  end
end
if un > 0 then
  local sig = table.concat(sig_parts, ',')
  local nowS = os.time()
  local stuck = (_G.__mail_sig == sig and (nowS - (_G.__mail_ts or 0)) < 600)
  if not stuck then
    _G.__mail_sig = sig
    _G.__mail_ts = nowS
    local rmm = f._rewardManager
    local rmt = getmetatable(rmm).__index
    pcall(rmt.SetAllReward, rmm, true)
    local done = 0
    for _, gid in ipairs(dirty_gids) do
      if pcall(rmt.ReadAndRewardGroup, rmm, gid) then done = done + 1 end
    end
    emit('mail', 'unread='..un..' grupos='..done)
  end
else
  _G.__mail_sig = nil
end
-- 5. regalos alianza — la lista es LAZY: fetch solo cuando giftNum>0 o cada
--    3 min (evita refrescos innecesarios de UI de alianza cada 45s).
local gm2 = DataCenter.AllianceGiftDataManager
local gn = 0
for _, g in pairs(gm2.giftInfoList or {}) do
  if tonumber(g.receiveState) == 0 then gn = gn + 1 end
end
local nowG = os.time()
if gn > 0 or (tonumber(gm2.giftNum) or 0) > 0
   or (nowG - (_G.__gift_fetch_ts or 0)) >= 180 then
  _G.__gift_fetch_ts = nowG
  pcall(SFSNetwork.SendMessage, MsgDefines.AllianceGiftList)
  gn = 0
  for _, g in pairs(gm2.giftInfoList or {}) do
    if tonumber(g.receiveState) == 0 then gn = gn + 1 end
  end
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
end -- not quiet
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
if not quiet and MARCH_PLACEHOLDER and _G.__march_send then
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
--    Prefiere rankInfoDic[0] (actualizado por al.battle.rank.info 0) y cae a
--    myAllianceDailyRank si aun no se ha pedido. Solo emitir si nm>0.
local acd = DataCenter.AllianceCompeteDataManager
if acd then
  local myUid = tostring(LuaEntry.Player.uid)
  local myAbbr = ''
  pcall(function()
    myAbbr = tostring(DataCenter.AllianceBaseDataManager.allianceBaseData.abbr or '')
  end)
  local me, mine, foe, nm = 0, 0, 0, 0
  local r0 = acd.rankInfoDic and acd.rankInfoDic[0]
  if type(r0) == 'table' and next(r0) ~= nil and myAbbr ~= '' then
    for _, p in pairs(r0) do
      if type(p) == 'table' then
        local s = tonumber(p.score) or 0
        if tostring(p.abbr or '') == myAbbr then
          nm = nm + 1
          mine = mine + s
          if tostring(p.uid) == myUid then me = s end
        else
          foe = foe + s
        end
      end
    end
  else
    for _, p in pairs(acd.myAllianceDailyRank or {}) do
      nm = nm + 1
      local s = tonumber(p.score) or 0
      mine = mine + s
      if tostring(p.uid) == myUid then me = s end
    end
    for _, p in pairs(acd.enemyAllianceDailyRank or {}) do
      foe = foe + (tonumber(p.score) or 0)
    end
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

# Speedups de cola + lote dinamico de hospital por tier real de tropa:
#   - Lee level y treat_time desde ArmyTemplateManager (T1-T10 automatico)
#   - Autocalibra la velocidad real de curacion desde la cola del hospital
#   - Usa GetServerTime() exacto (no os.time local) para no pasarse jamas
#   - Reglas anti-exceso en curas (type2=4):
#       1) Espera ayudas de alianza (heal_su_wait_help_secs, def 120s)
#       2) Nunca gasta un item mas grande que el tiempo restante (cero desperdicio)
#       3) Respeta reserva minima de inventario (heal_su_reserve_mins, def 360m)
#       4) Tope por cola (heal_su_max_mins, def 60m)
LUA_SU_FN = r"""
_G.__heal_cfg = HEAL_CFG_PLACEHOLDER
_G.__srv_now_ms = function()
  local ok, st = pcall(function() return UITimeManager.GetInstance():GetServerTime() end)
  if ok and tonumber(st) and tonumber(st) > 1000000000000 then return tonumber(st) end
  return math.floor(os.time() * 1000)
end
_G.__heal_calibrate = function(q, hosp)
  if not q or not hosp then return end
  local st = tonumber(q.startTime) or 0
  local et = tonumber(q.endTime) or 0
  if et <= st or (et - st) < 30000 then return end
  local atm = DataCenter.ArmyTemplateManager
  if not atm then return end
  local base_sec = 0
  for id, h in pairs(hosp.allHospital or {}) do
    local hl = tonumber(h.heal) or 0
    if hl > 0 then
      local ok, tpl = pcall(function() return atm:GetArmyTemplate(tonumber(id) or 0) end)
      if ok and type(tpl) == 'table' and tonumber(tpl.treat_time) then
        base_sec = base_sec + hl * tonumber(tpl.treat_time)
      end
    end
  end
  if base_sec > 0 then
    local real_sec = (et - st) / 1000.0
    local spd = base_sec / real_sec
    if spd >= 0.5 and spd <= 25.0 then
      _G.__heal_speed = spd
    end
  end
end
_G.__heal_pick_batch = function(hosp, hosp_fin)
  local cfg = _G.__heal_cfg or {}
  local target_sec = (tonumber(cfg.batch_mins) or 60) * 60
  if target_sec < 300 then target_sec = 300 end
  local spd = tonumber(_G.__heal_speed) or 4.5
  local atm = DataCenter.ArmyTemplateManager
  local cands = {}
  for id, h in pairs((hosp and hosp.allHospital) or {}) do
    local d = tonumber(h.dead) or 0
    local cur = tonumber(h.heal) or 0
    if d > 0 and (hosp_fin or cur == 0) then
      local aid = tonumber(id) or 0
      local lv, tt = 0, 192
      if atm and aid > 0 then
        local ok, tpl = pcall(function() return atm:GetArmyTemplate(aid) end)
        if ok and type(tpl) == 'table' then
          lv = tonumber(tpl.level) or 0
          tt = tonumber(tpl.treat_time) or 192
        end
      end
      cands[#cands+1] = {id=aid, dead=d, lv=lv, sec=math.max(1.0, tt / spd)}
    end
  end
  -- Priorizar el tier mas alto primero (ej. T8 antes que T7/T6)
  table.sort(cands, function(a, b)
    if a.lv ~= b.lv then return a.lv > b.lv end
    return a.id > b.id
  end)
  local arr, total, rem = {}, 0, target_sec
  for _, c in ipairs(cands) do
    if rem < c.sec and total > 0 then break end
    local max_n = math.max(1, math.floor(rem / c.sec))
    local n = math.min(c.dead, max_n)
    if n > 0 then
      arr[c.id] = n
      total = total + n
      rem = rem - n * c.sec
    end
  end
  return arr, total
end
_G.__su_apply = function(q, t2)
  local cfg = _G.__heal_cfg or {}
  local nowMs = _G.__srv_now_ms()
  local rem = (tonumber(q.endTime) or 0) - nowMs
  -- En hospital (type=3), esperar primero ayudas de alianza antes de gastar items
  if tonumber(q.type) == 3 then
    local waitS = tonumber(cfg.wait_help_secs) or 120
    local startMs = tonumber(q.startTime) or 0
    if waitS > 0 and startMs > 0 and (nowMs - startMs) < waitS * 1000 then
      return 0
    end
  end
  if rem < 60000 then return 0 end  -- <60s: deja terminar gratis sin desperdiciar
  local tm = DataCenter.ItemTemplateManager
  local inv = {}
  local tot_inv_sec = 0
  for k,v in pairs(DataCenter.ItemData.ItemInfos or {}) do
    if type(v)=='table' and v.itemId then
      local t = tm:GetItemTemplate(tonumber(v.itemId) or 0)
      if t and tonumber(t.type2) == t2 then
        local n = tonumber(v.count) or 0
        local val,u = tostring(t.para1 or ''):match('(%d+);(%a)')
        local sec = (tonumber(val) or 0) * ({s=1,m=60,h=3600,d=86400})[u or 's']
        if n > 0 and sec > 0 then
          inv[#inv+1] = {id=tonumber(v.itemId), n=n, sec=sec}
          tot_inv_sec = tot_inv_sec + n * sec
        end
      end
    end
  end
  if #inv == 0 then return 0 end
  local budget_sec = math.floor(rem / 1000)
  if tonumber(q.type) == 3 and t2 == 4 then
    local res_sec = (tonumber(cfg.reserve_mins) or 360) * 60
    local avail_sec = tot_inv_sec - res_sec
    if avail_sec < 60 then return 0 end
    local max_q_sec = (tonumber(cfg.max_su_mins) or 60) * 60
    budget_sec = math.min(budget_sec, avail_sec, max_q_sec)
  end
  if budget_sec < 60 then return 0 end
  table.sort(inv, function(a,b) return a.sec > b.sec end)
  local used = 0
  for _,it in ipairs(inv) do
    if budget_sec < it.sec then
      -- nunca usar un item mas grande que el tiempo/presupuesto restante
    else
      local n = math.min(it.n, math.floor(budget_sec / it.sec))
      if n > 0 then
        pcall(SFSNetwork.SendMessage, 'queue.ccd.m.new',
              {isGold=0, qUUID=q.uuid, itemIDs=tostring(it.id)..';'..n})
        budget_sec = budget_sec - n * it.sec
        used = used + n
      end
    end
  end
  return used
end
-- dedup por uuid->endTime: el server rebaja endTime tras CADA item, asi
-- que re-aplicamos cuando el estado avanza (respetando wait_help/reserva).
_G.__su_sent = _G.__su_sent or {}
_G.__su_fresh = function(q)
  local nowMs = _G.__srv_now_ms()
  if tonumber(q.type) == 3 then
    local waitS = tonumber((_G.__heal_cfg or {}).wait_help_secs) or 120
    local startMs = tonumber(q.startTime) or 0
    if waitS > 0 and startMs > 0 and (nowMs - startMs) < waitS * 1000 then
      return false
    end
  end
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
_G.__qfin_hist = _G.__qfin_hist or {}
_G.__help_sent = _G.__help_sent or {}
local nowS = os.time()
if okQ and allQ then
  for _,q in pairs(allQ) do
    local real = q.uuid and q.funcUuid and tonumber(q.funcUuid) ~= 0
    if real then
      local st = tonumber(q.state) or 0
      local et = tonumber(q.endTime) or 0
      local uk = tostring(q.uuid)
      -- OJO: slots inactivos (ej. hospital/edificio con state=0 y endTime=0)
      -- devuelven q:IsEnd()==true! Solo cobrar colas activas con endTime>0.
      -- state==3 = cola terminada esperando despacho (ej. soldados curados).
      local ended = (st ~= 0) and (et > 0) and (st == 3 or (q.IsEnd and q:IsEnd()))
      if ended then
        local h = _G.__qfin_hist[uk]
        local tries = (h and h.et == et) and (h.n or 0) or 0
        local lastTs = (h and h.et == et) and (h.ts or 0) or 0
        if tries < 2 or (nowS - lastTs) >= 600 then
          _G.__qfin_hist[uk] = {et=et, n=tries + 1, ts=nowS}
          pcall(SFSNetwork.SendMessage, 'queue.finish', {uuid=q.uuid})
          cobradas = cobradas + 1
          if tonumber(q.type) == 3 then hosp_fin = true end
        end
      elseif st == 2 then
        local helpKey = uk .. ':' .. tostring(q.startTime or 0)
        local lasth = _G.__help_sent[helpKey]
        if type(lasth) ~= 'number' then lasth = 0 end
        if tonumber(q.isHelped) == 0 and (nowS - lasth) >= 15 then
          _G.__help_sent[helpKey] = nowS
          pcall(hlpt.SendCallHelp, hlp, q.uuid, 1, tonumber(q.type) or 3, q.itemId)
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
-- hospital: autocalibra velocidad y encola lote dinamico (~1h, por tier real)
-- si hay heridos y ninguna cola curando.
local hosp = DataCenter.HospitalManager
local hq = qd and qd:GetQueueByType(NewQueueType.Hospital)
if hq then _G.__heal_calibrate(hq, hosp) end
local hq_running = (hq and tonumber(hq.state) == 2 and not hosp_fin)
if hosp:IsHaveInjuredSolider() and not hq_running then
  local arr, total = _G.__heal_pick_batch(hosp, hosp_fin)
  if total > 0 then
    pcall(SFSNetwork.SendMessage, 'hospital.cure', {arr=arr, gold=0})
    emit('cure', total)
  end
end
return table.concat(out, ';')
"""

# Solicita al servidor el ranking oficial de Duelo de Alianzas:
#   0 = Ranking Diario (hoy), 1 = Ranking Semanal, 2 = Ranking del Torneo (4 sem),
#   3 = Dias anteriores de esta semana (1=Lun .. ayer).
LUA_VS_RANK_REQ = r"""
local ok, e = pcall(SFSNetwork.SendMessage, MsgDefines.AllianceCompeteRankList, MODE_PLACEHOLDER)
return tostring(ok) .. ':' .. tostring(e)
"""

# Snapshot VS diario por jugador: prefiere rankInfoDic[0] (refrescado por
# al.battle.rank.info 0) y cae a myAllianceDailyRank / enemyAllianceDailyRank.
LUA_VS_DUMP = r"""
local acd = DataCenter.AllianceCompeteDataManager
if not acd then return '' end
local myAbbr = ''
pcall(function()
  myAbbr = tostring(DataCenter.AllianceBaseDataManager.allianceBaseData.abbr or '')
end)
local function clean(nm)
  return tostring(nm or '?'):gsub('[;=|\r\n\t]', ' ')
end
local r0 = acd.rankInfoDic and acd.rankInfoDic[0]
if type(r0) == 'table' and next(r0) ~= nil and myAbbr ~= '' then
  local ma, fa = {}, {}
  for _, p in pairs(r0) do
    if type(p) == 'table' then
      local row = clean(p.name)..'='..tostring(tonumber(p.score) or 0)
      if tostring(p.abbr or '') == myAbbr then ma[#ma+1] = row
      else fa[#fa+1] = row end
    end
  end
  if #ma > 0 then
    return 'M|'..table.concat(ma, ';')..'||F|'..table.concat(fa, ';')
  end
end
local function pack(lst)
  local a = {}
  for _, p in pairs(lst or {}) do
    a[#a+1] = clean(p.name)..'='..tostring(tonumber(p.score) or 0)
  end
  return table.concat(a, ';')
end
return 'M|'..pack(acd.myAllianceDailyRank)..'||F|'..pack(acd.enemyAllianceDailyRank)
"""

# Ranking oficial VS desde rankInfoDic:
#   MODE=1 (Semanal, solo mi alianza): filas 'uid\tname\tscore'
#   MODE=2 (Torneo 4 semanas, mi alianza): filas 'uid\tname\tscore'
#   MODE=3 + DAY=1..6 (Dia pasado de esta semana): 'M|name=score;...||F|name=score;...'
LUA_VS_OFFICIAL_DUMP = r"""
local acd = DataCenter.AllianceCompeteDataManager
if not acd or type(acd.rankInfoDic) ~= 'table' then return '' end
local mode = MODE_PLACEHOLDER
local day_idx = DAY_PLACEHOLDER
local myAbbr = ''
pcall(function()
  myAbbr = tostring(DataCenter.AllianceBaseDataManager.allianceBaseData.abbr or '')
end)
local function clean(nm)
  return tostring(nm or '?'):gsub('[;=|\r\n\t]', ' ')
end
if mode == 3 then
  local r3 = acd.rankInfoDic[3]
  local lst = type(r3) == 'table' and r3[day_idx] or nil
  if type(lst) ~= 'table' or next(lst) == nil or myAbbr == '' then return '' end
  local ma, fa = {}, {}
  for _, p in pairs(lst) do
    if type(p) == 'table' then
      local row = clean(p.name)..'='..tostring(tonumber(p.score) or 0)
      if tostring(p.abbr or '') == myAbbr then ma[#ma+1] = row
      else fa[#fa+1] = row end
    end
  end
  if #ma == 0 then return '' end
  return 'M|'..table.concat(ma, ';')..'||F|'..table.concat(fa, ';')
end
local lst = acd.rankInfoDic[mode]
if type(lst) ~= 'table' or next(lst) == nil then return '' end
local out = {}
for _, p in pairs(lst) do
  if type(p) == 'table' then
    local ab = tostring(p.abbr or '')
    if mode == 2 or myAbbr == '' or ab == '' or ab == myAbbr then
      out[#out+1] = tostring(p.uid or '')..'\t'..clean(p.name)..'\t'..tostring(tonumber(p.score) or 0)
    end
  end
end
return table.concat(out, '\n')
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
--     '<src>;<dst>' 0 <nil> true <formationParam:SFSObject> <serverId> -1 false -1 false 0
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
      0, nh, true, fp, tonumber(LuaEntry.Player.serverId) or 0, -1, false, -1, false, 0)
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
        local st = tonumber(q.state) or 0
        local et = tonumber(q.endTime) or 0
        if (st ~= 0) and (et > 0) and (st == 3 or (q.IsEnd and q:IsEnd())) then
          local finKey = uk .. ':' .. tostring(et)
          if not _G.__fin_sent[finKey] then
            _G.__fin_sent[finKey] = true
            pcall(SFSNetwork.SendMessage, 'queue.finish', {uuid=q.uuid})
            if tonumber(q.type) == 3 then hosp_fin = true end
            print('[EVQ] cola '..tostring(q.type)..' fin -> queue.finish')
          end
        elseif st == 2 then
          -- Clave por uuid:startTime (el hospital reutiliza el mismo uuid en
          -- cada tanda!). Reintento cada 15s mientras isHelped==0.
          -- Wire real: al.call.help uuid, 1, q.type, q.itemId
          local helpKey = uk .. ':' .. tostring(q.startTime or 0)
          local lasth = _G.__help_sent[helpKey]
          if type(lasth) ~= 'number' then lasth = 0 end
          if tonumber(q.isHelped) == 0
             and os.time() - lasth >= 15 then
            _G.__help_sent[helpKey] = os.time()
            pcall(hlpt.SendCallHelp, hlp, q.uuid, 1, tonumber(q.type) or 3, q.itemId)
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
      local hq = qd and qd:GetQueueByType(NewQueueType.Hospital)
      if hq then _G.__heal_calibrate(hq, hosp) end
      local hq_running = (hq and tonumber(hq.state) == 2 and not hosp_fin)
      if hosp:IsHaveInjuredSolider() and not hq_running then
        local arr, total = _G.__heal_pick_batch(hosp, hosp_fin)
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
-- ayuda instantanea por evento:
--   1) UpdateHelpInfoList (al poblar otherHelpInfoList) -> RenderHelp + al.help.all
--   2) SetHelpNum (push.al.help.new: cuando aparece la manito sin abrir panel!)
--      -> al.help.all <server_ms> en <1s con throttle de 3s.
-- El cap de puntos (1000/dia) solo frena MIS puntos — la ayuda al aliado
-- sigue acelerando su cola. _G.__evh_count permite reportarlo en watch.log.
_G.__evh_count = _G.__evh_count or 0
_G.__helped_ids = _G.__helped_ids or {}
local hhm = getmetatable(DataCenter.AllianceHelpDataManager).__index
if not _G.__hhook_v2 and type(hhm.UpdateHelpInfoList) == 'function' then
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
        _G.__evh_count = (_G.__evh_count or 0) + n
        pcall(ht.OnHelpAll, hm)
        local nowMs = (_G.__srv_now_ms and _G.__srv_now_ms()) or (os.time() * 1000)
        pcall(SFSNetwork.SendMessage, 'al.help.all', nowMs)
        print('[EVH] ayudas instantaneas='..n)
      end
    end)
    return r
  end
end
if not _G.__hhook_setnum_v1 and type(hhm.SetHelpNum) == 'function' then
  _G.__hhook_setnum_v1 = true
  local osn = hhm.SetHelpNum
  hhm.SetHelpNum = function(self, num, ...)
    local r = osn(self, num, ...)
    pcall(function()
      local n = tonumber(num) or 0
      local nowS = os.time()
      if n > 0 and (nowS - (_G.__help_all_ts or 0)) >= 3 then
        _G.__help_all_ts = nowS
        _G.__evh_count = (_G.__evh_count or 0) + n
        local nowMs = (_G.__srv_now_ms and _G.__srv_now_ms()) or (nowS * 1000)
        pcall(SFSNetwork.SendMessage, 'al.help.all', nowMs)
      end
    end)
    return r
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
# Correo: gate O(1) = unreadCount por grupo (18 lecturas de entero = 0.00 ms).
# JAMAS iterar pairs(g.mails / g.mailDict) en XLua (~800 mails = ~21s freeze).
LUA_MAIL_CLAIM = r"""
local f = DataCenter.MailFacade
local gm = f._groupManager
local gmt = getmetatable(gm).__index
local un = 0
local dirty_gids = {}
for gid = 1, 18 do
  local ok, g = pcall(gmt.GetGroup, gm, gid)
  if ok and g then
    local gu = tonumber(g.unreadCount) or 0
    if gu > 0 then
      un = un + gu
      dirty_gids[#dirty_gids+1] = gid
    end
  end
end
if un <= 0 then return 'pend=0' end
local rm = f._rewardManager
local rmt = getmetatable(rm).__index
pcall(rmt.SetAllReward, rm, true)
local done = 0
for _, gid in ipairs(dirty_gids) do
  if pcall(rmt.ReadAndRewardGroup, rm, gid) then done = done + 1 end
end
return 'unread='..un..' grupos='..done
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

# Detecta si el jugador tiene abierto un panel interactivo (rally, jefe/tirano,
# alianza, correo, heroes, tienda, marcha, etc.) para entrar en modo silencioso
# y no abrir/cerrar popups ni disparar refrescos que muevan el scroll manual.
LUA_UI_BUSY = r"""
local um = UIManager and UIManager.Instance
if not um or not um.windows then return '' end
local ignore = {
  UIAlarm=1, UINoticeTips=1, UIMultiLanguageFloatingBall=1,
  TouchScreenEffect=1, MainUI_SU=1, UIWorldBlackTile=1,
  UIMainMiniMap=1, UIWorldPoint=1, UICommonMessageBar=1,
  UIChatNew=1, UIWaitNet=1, UIFlyTips=1, UIToast=1,
  UICommonTips=1, UIWorldHud=1, UIWorldCityHud=1,
  UICommonRewardPopUp=1, UIGiftPackageRewardGet=1, UIRewardPopUp=1,
  UICommonRewardGetPopUp=1, UIRewardGetPopUp=1, UIGetRewardPopUp=1,
}
local active = {
  'Panel', 'Rally', 'War', 'Boss', 'Tyrant', 'Alliance', 'Mail',
  'Hero', 'Science', 'Tech', 'March', 'Formation', 'Shop', 'Bag',
  'Event', 'Activity', 'Rank', 'Battle', 'Arena', 'Canyon', 'Truck',
  'Radar', 'Hospital', 'Train', 'Build', 'Setting', 'Profile',
  'Confirm', 'Dialog', 'Select', 'List', 'Detail', 'PopUp',
}
for name, _ in pairs(um.windows) do
  local s = tostring(name)
  if not ignore[s] then
    for _, pat in ipairs(active) do
      if s:find(pat, 1, true) then return s end
    end
  end
end
return ''
"""

# Cierra SOLO popups transitorios de recompensa conocidos tras claims del bot.
# Lista blanca estricta: JAMAS destruir *Panel ni ventanas interactivas del
# usuario (ej. UIAllianceBossRewardAndRankPanel).
LUA_DISMISS_REWARD = r"""
local um = UIManager and UIManager.Instance
if not um or not um.windows then return 'cerradas=0' end
local mt = getmetatable(um).__index
local allow = {
  UICommonRewardPopUp = 1,
  UIGiftPackageRewardGet = 1,
  UIRewardPopUp = 1,
  UICommonRewardGetPopUp = 1,
  UIRewardGetPopUp = 1,
  UIGetRewardPopUp = 1,
}
local closed = {}
for name, _ in pairs(um.windows) do
  local s = tostring(name)
  if allow[s] then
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
# Lote dinamico por defecto = 60 min (1h) leyendo tier/treat_time reales.
HEAL_BATCH = {'107207': 100, '107107': 32, '107007': 42}
LUA_HEAL = LUA_SU_FN + r"""
local hm = DataCenter.HospitalManager
-- cobrar cola terminada primero (si quedo IsEnd sin cobrar)
-- OJO: la cola tiene uuid Y funcUuid — el mensaje capturado usa 'uuid'
local qd = DataCenter.QueueDataManager
local q = qd:GetQueueByType(NewQueueType.Hospital)
if q then _G.__heal_calibrate(q, hm) end
-- ayuda pendiente en cola corriendo: revisar ANTES del early-return —
-- con todos los heridos en tratamiento (dead=0) IsHaveInjuredSolider da
-- falso y la ayuda de la cola quedaba huérfana sin pedir
local hlp0 = DataCenter.AllianceHelpDataManager
local hlp0t = getmetatable(hlp0).__index
local solo_help = ''
if q and q.uuid and tonumber(q.isHelped) == 0 and tonumber(q.state) == 2
   and not (q.IsEnd and q:IsEnd()) then
  pcall(hlp0t.SendCallHelp, hlp0, q.uuid, 1, tonumber(q.type) or 3, q.itemId)
  solo_help = ' help_pedida'
end
if not hm:IsHaveInjuredSolider() then return 'sin heridos'..solo_help end
local cobrada = 0
if q and q.uuid and (tonumber(q.state) or 0) ~= 0
   and (tonumber(q.endTime) or 0) > 0
   and (tonumber(q.state) == 3 or (q.IsEnd and q:IsEnd())) then
  pcall(SFSNetwork.SendMessage, 'queue.finish', {uuid=q.uuid})
  cobrada = 1
end
local espera = 0
for _, h in pairs(hm.allHospital or {}) do
  espera = espera + (tonumber(h.dead) or 0)
end
local arr, total = {}, 0
if not (q and tonumber(q.state) == 2 and cobrada == 0) then
  arr, total = _G.__heal_pick_batch(hm, cobrada == 1)
end
local hlp = DataCenter.AllianceHelpDataManager
local hlpt = getmetatable(hlp).__index
if total == 0 then
  -- sin lote nuevo: aun asi pedir ayuda si la cola corre y no esta pedida
  local help = ''
  if q and q.uuid and tonumber(q.isHelped) == 0 then
    pcall(hlpt.SendCallHelp, hlp, q.uuid, 1, tonumber(q.type) or 3, q.itemId)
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
  pcall(hlpt.SendCallHelp, hlp, q2.uuid, 1, tonumber(q2.type) or 3, q2.itemId)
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


LUA_MEMBERS_DUMP = r"""
local m = DataCenter.AllianceMemberDataManager
local p = LuaEntry and LuaEntry.Player
local myUid = p and tostring(p.uid or '') or ''
local myPow = p and tonumber(p.power) or 0
local out = {}
for uid, v in pairs(m.allianceMembers or {}) do
  local u = tostring(v.uid or uid)
  local pw = (u == myUid and myPow > 0) and myPow or (tonumber(v.power) or 0)
  out[#out+1] = table.concat({u,
    tostring(v.name or '?'), tostring(v.rank or 0),
    tostring(pw), tostring(v.armyKill or 0),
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

LUA_PRESENCE = r"""
local m = DataCenter.AllianceMemberDataManager
local out = {}
for uid, v in pairs(m.allianceMembers or {}) do
  out[#out+1] = tostring(uid) .. '\t' .. tostring(v.name or '?')
    .. '\t' .. tostring(v.online and 1 or 0)
end
return table.concat(out, '\n')
"""

LUA_USER_LOOKUP_SEND = r"""
local ok, e = pcall(function()
  local m = MsgDefines.GetNewUserInfo or 'get.new.user.info'
  return SFSNetwork.SendMessage(m, 'UID_PLACEHOLDER')
end)
return tostring(ok) .. ':' .. tostring(e)
"""

LUA_USER_LOOKUP_READ = r"""
local ok, res = pcall(function()
  local pim = DataCenter.PlayerInfoDataManager
  local op = pim and pim.otherPlayerData
  local d = op and op['UID_PLACEHOLDER']
  if not d then return 'MISS' end
  local function clean(s)
    return tostring(s or ''):gsub('[\r\n\t|]+', ' ')
  end
  return table.concat({
    'OK',
    clean(d.name),
    clean(d.alAbbr),
    clean(d.allianceName),
    tostring(tonumber(d.rank) or 0),
    tostring(tonumber(d.baseLevel) or 0),
    tostring(tonumber(d.power) or 0),
    tostring(tonumber(d.armyKill) or 0),
    tostring(tonumber(d.serverId) or 0),
    tostring(tonumber(d.banType) or 0),
  }, '|')
end)
return ok and tostring(res) or ('ERR:' .. tostring(res))
"""

# Arbol personal de tecnologia (100% lectura pasiva en memoria — sin red).
# Devuelve filas tab\tpro\tst\tulv\tord\tname (nombre real via Localization.GetString)
# y opcionalmente CUR\tid\tlv + HQ\tlv.
LUA_SCIENCE_DUMP = r"""
local stm = DataCenter.ScienceTemplateManager
local sm  = DataCenter.ScienceManager
if not stm then return '' end
local loc = _G.Localization
local function tr(k)
  if loc and type(loc.GetString) == 'function' and k then
    local ok, v = pcall(loc.GetString, tonumber(k) or tostring(k))
    if not ok or type(v) ~= 'string' or v == '' then
      ok, v = pcall(loc.GetString, tostring(k))
    end
    if ok and type(v) == 'string' and v ~= '' then
      return v:gsub('[\r\n\t]+', ' ')
    end
  end
  return ''
end
local out = {}
local p = LuaEntry and LuaEntry.Player
local hq = 0
pcall(function()
  local am = DataCenter.AllianceMemberDataManager
  if p and am and am.allianceMembers then
    local me = am.allianceMembers[p.uid] or am.allianceMembers[tostring(p.uid)]
    if me and tonumber(me.mainCityLv) then hq = tonumber(me.mainCityLv) end
  end
end)
out[#out+1] = 'HQ\t' .. tostring(hq)
local okc, cur = pcall(function() return sm and sm:GetSearchingScienceTemplate() end)
if okc and type(cur) == 'table' then
  out[#out+1] = string.format('CUR\t%s\t%s', tostring(cur.id or ''), tostring(cur.level or ''))
end
local tabs = {}
for id, t in pairs(stm.scienceTabTemplateDic or {}) do
  tabs[#tabs+1] = {tonumber(id) or 0, t}
end
table.sort(tabs, function(a, b) return (tonumber(a[2].order) or 99) < (tonumber(b[2].order) or 99) end)
for _, item in ipairs(tabs) do
  local id, t = item[1], item[2]
  local okp, pro = pcall(function() return stm:GetScienceTabPro(id) end)
  local oks, st  = pcall(function() return stm:GetTabState(id) end)
  out[#out+1] = string.format('%d\t%.4f\t%d\t%s\t%d\t%s',
    id, tonumber(pro) or 0, tonumber(st) or 0,
    tostring(t.unlock_level or ''), tonumber(t.order) or 99,
    tr(t.name))
end
return table.concat(out, '\n')
"""

# Solicitudes pendientes de ingreso a la alianza (100% SOLO LECTURA).
# Nunca acepta ni rechaza solicitudes — solo consulta la lista para pre-screening.
LUA_APPLY_REQ = "pcall(SFSNetwork.SendMessage, MsgDefines.AlApplyList) return 'ok'"

LUA_APPLY_DUMP = r"""
local am = DataCenter and DataCenter.AllianceMemberDataManager
if not am then return '' end
local out = {}
local seen = {}
local function scan(tbl)
  if type(tbl) ~= 'table' then return end
  for k, m in pairs(tbl) do
    if type(m) == 'table' then
      local uid = tostring(m.uid or m.playerId or m.userId or k or '')
      local nm = tostring(m.name or m.playerName or ''):gsub('[\r\n\t|]+', ' ')
      if nm ~= '' and not seen[uid .. '|' .. nm] then
        seen[uid .. '|' .. nm] = true
        local pwr = tonumber(m.power or m.fightPower or 0) or 0
        local hq  = tonumber(m.mainCityLv or m.cityLv or m.hqLevel or m.level or 0) or 0
        local kil = tonumber(m.armyKill or m.kill or m.kills or 0) or 0
        local srv = tonumber(m.curServerId or m.serverId or m.server or 0) or 0
        local ts  = tonumber(m.applyTime or m.createTime or m.time or 0) or 0
        out[#out+1] = string.format('%s\t%s\t%.0f\t%d\t%.0f\t%d\t%.0f',
          uid, nm, pwr, hq, kil, srv, ts)
        if #out >= 50 then return end
      end
    end
  end
end
scan(am.memberApplyList)
scan(am.cacheApplyList)
return table.concat(out, '\n')
"""
