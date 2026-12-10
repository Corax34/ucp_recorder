"""Portable LuaJIT regressions; no game process or native patching required.

Run: python -m pip install lupa && python -m unittest discover -s tests -v
"""
from pathlib import Path
import unittest
from lupa.luajit21 import LuaRuntime

ROOT = Path(__file__).resolve().parents[1]


class RecorderTests(unittest.TestCase):
    def setUp(self):
        self.lua = LuaRuntime(unpack_returned_tuples=True)
        self.lua.globals().source_root = ROOT.as_posix()
        self.lua.execute(r'''
package.path = source_root .. '/?.lua;' .. package.path
printed={}; print=function(...) printed[#printed+1]={...} end
ERROR=-2; log=function(...) print(...) end
memory, bytes, callbacks, files, handles, scheduled = {}, {}, {}, {}, {}, 0
local nextAddress = 0x10000000
core = {
  allocate = function(size) local a=nextAddress; nextAddress=a+size+16; return a end,
  readByte = function(a) return bytes[a] or 0 end,
  readInteger = function(a) return memory[a] or 0 end,
  writeInteger = function(a,v) memory[a]=v end,
  readSmallInteger = function(a) return memory[a] or 0 end,
  writeSmallInteger = function(a,v) memory[a]=v end,
  readBytes = function(a,n) local t={}; for i=1,n do t[i]=bytes[a+i-1] or 0 end; return t end,
  readString = function(a,n)
    local t={}; for i=1,n do t[i]=string.char(bytes[a+i-1] or 0) end
    return table.concat(t)
  end,
  writeBytes = function(a,t) for i,v in ipairs(t) do bytes[a+i-1]=v end end,
  writeCode = function() end, copyMemory = function() end,
  AssemblyLambda = function(s,vars) return {assembly=s, variables=vars} end,
  detourCode = function(f,a) callbacks[a]=f end, insertCode = function() end,
  allocateCode = function() nextAddress=nextAddress+128; return nextAddress end,
  exposeCode = function() return function() scheduled=scheduled+1 end end,
}
configFinal={}
utils = {createLuaFunctionWrapper=function() return 0 end}
afterInitCallbacks={}
hooks = {registerHookCallback=function(name,callback)
 assert(name=='afterInit'); afterInitCallbacks[#afterInitCallbacks+1]=callback
end}
function fireAfterInit()
 for _,callback in ipairs(afterInitCallbacks) do callback() end
end
json = {encode=function(_,value) return value end, decode=function(_,value) return value end}
io.open = function(path,mode)
  mode=mode:gsub('b','')
  if path==failPath then return nil, 'injected failure' end
  if mode=='r' and not files[path] then return nil, 'missing' end
  if mode=='w' then files[path]={} end
  local cursor=0
  local handle={closed=false}
  function handle:read() cursor=cursor+1; return files[path][cursor] end
  function handle:write(line) table.insert(files[path],line); return self end
  function handle:flush() return true end
  function handle:close() assert(not self.closed); self.closed=true; return true end
  function handle:seek(_,offset) cursor=offset; return offset end
  handles[#handles+1]=handle
  return handle
end
os.remove=function(path) files[path]=nil; return true end
realNative = require('code/native')
realNative.profile={addresses=setmetatable({}, {__index=function(_,a) return a end})}
-- Session/dispatch fixtures replace the OS hashing boundary; native-hash has its own real API tests.
require('code/native-hash').sha256=function(data) return sha.sha256(data) end
Recorder = require('code/replay-streams')
function fixture(name)
  local r=Recorder:new({name=name,rngLogMethod='trace'})
  files[r.commandsFileName]={}
  files[r.rngFileName]={}
  files[r.infoFileName]={{gameType=0,mapSeed=1,matchSeed=1,RNGvalue1=1,RNGvalue2=1,RNGindex1=1,RNGindex2=1}}
  return r
end
function resourceState(value) local t={}; for i=1,200 do t[i]=value or 0 end; return t end
function command(tick) return {time=tick or 1,commandCategory=34,player=1,size=1,data='01'} end
function allClosed() for _,h in ipairs(handles) do assert(h.closed) end end
''')

    def check(self, script):
        self.lua.execute(script)

    def test_reset_drops_prefetch_and_is_idempotent(self):
        self.check('''
local r=fixture('cache'); files[r.commandsFileName]={command(685)}
r:openFiles('r'); assert(r:peekCommand().time==685)
r:reset(); r:reset(); files[r.commandsFileName]={command(114)}
r:openFiles('r'); assert(r:consumeSavedCommand().time==114)
r:reset(); allClosed()
''')

    def test_missing_and_partial_files_do_not_commit_state(self):
        self.check('''
local r=Recorder:new({name='missing'}); memory[0x191de0c]=777
assert(not pcall(function() r:openFiles('r') end))
assert(r.mode=='none' and memory[0x191de0c]==777); r:reset()
failPath=r.rngFileName
assert(not pcall(function() r:openFiles('w') end))
assert(r.mode=='none' and not files[r.commandsFileName]); allClosed()
''')

    def test_preserves_local_player(self):
        self.check('''
local r=fixture('player'); memory[0x191de0c]=777; memory[0x01a275dc]=3
r:openFiles('r'); r:reset()
assert(memory[0x191de0c]==777 and memory[0x01a275dc]==3)
''')

    def test_real_init_callbacks_return_register_changes(self):
        self.check('''
package.loaded['code/native']={profile={name='SHC'},verify=function() end,addr=function(a) return a end}
local sites=require('code/engine-sites').SHC
for _,key in ipairs({'maintenance','world'}) do
 local site=require('code/maintenance-native').profiles.SHC[key]
 core.writeBytes(site.address,site.bytes)
end
for _,site in pairs(sites) do
 if type(site)=='table' then core.writeBytes(site.address,site.bytes) end
end
for _,site in pairs(require('code/ui-sites').SHC) do core.writeBytes(site.address,site.bytes) end
for _,site in ipairs(require('code/scoped-sites').SHC) do core.writeBytes(site.address,site.bytes) end
for _,site in pairs(require('code/network-sites').SHC) do core.writeBytes(site.address,site.bytes) end
local history=require('code/history-sites').SHC
for _,name in ipairs({'prepareList','prepare','action','frame','helpText'}) do local s=history[name]; core.writeBytes(s.address,s.bytes) end
for _,s in ipairs(history.operands) do core.writeBytes(s.address,s.bytes) end
core.writeBytes(0x4d1700,{139,68,36,4,163,88,86,223,0}); core.writeBytes(0x4d172a,{232})
local result=require('code/match-results').sites.SHC; core.writeBytes(result.address,result.bytes)
local world=require('code/world-hash-sites').SHC; core.writeBytes(world.address,world.bytes)
local inputSites={
 {'^E9',0x434949,{0xe9,2,8,16,0}},
 {'^8B 0D',0x4349c9,{0x8b,0x0d,0xec,0x7b,0xfe,1}},
 {'^8B 44 24 04',0x4393c0,{0x8b,0x44,0x24,4,0x83,0xf8,0x14}},
 {'^57 33 FF',0x446920,{0x57,0x33,0xff,0x39,0x3d,0,0xe3,0x91,1}},
 {'^8B 74 24 64',0x4b43f9,{0x8b,0x74,0x24,0x64,0x83,0xc6,0xd0}},
 {'83 F8 3D$',0x4b4636,{0xb9,0x38,0x7f,0x38,1}},
 {'6A 00 6A 10',0x444f85,{0xb9,0x38,0x7f,0x38,1}},
 {'6A 00 6A 0E',0x44503b,{0xb9,0x38,0x7f,0x38,1}},
 {'^89 . 85',0x431ac8,{0x89,0x34,0x85,0x5c,0x7f,0x38,1}},
 {'^89 3D',0x4449fe,{0x89,0x3d,0x90,0x84,0x38,1}},
 {'^89 1D',0x444a0b,{0x89,0x1d,0x90,0x84,0x38,1}},
}
for _,site in ipairs(inputSites) do core.writeBytes(site[2],site[3]) end
core.writeInteger(0x43494a,0x535150-0x43494e)
core.writeInteger(0x434a83,0x4378a3-0x434a87)
core.writeInteger(0x4b4418,0x4b3bd3-0x4b441c)
core.writeInteger(0x4b4653,0x4b3bd3-0x4b4657)
core.AOBScan=function(pattern)
 for _,site in ipairs(inputSites) do if pattern:match(site[1]) then return site[2] end end
end
core.hookCode=function() return function() return 0 end end
core.writeString=function() end
core.callTo=function() return {} end
package.loaded['code/sessions']={captureSettings=function() end}
modules={ui={access=function() return {manager={lookupMenu=function(id) return 0x90000+id*100 end}} end},
 cffi={cffi=function() return {tonumber=tonumber,cast=function(_,v) return v end} end}}
local module=dofile(source_root..'/init.lua')
module:enable({rngLogMethod='trace',useFixedSeed=true,fixedSeed=123})
fireAfterInit()
assert(core.readInteger(module.recorder.engine.scope)==0)
assert(callbacks[0x46a74a]==nil) -- seed changes live inside the native scope gate
-- Session playback keeps the native single-player identity path intact.
assert(callbacks[0x47eaf0]==nil)
''')

    def test_native_verification_fails_before_installing_hooks(self):
        self.check('''
local module=dofile(source_root..'/init.lua')
assert(module:enable({}).status=='waiting')
fireAfterInit()
assert(module.startup.status=='disabled')
assert(next(callbacks)==nil)
''')


if __name__ == '__main__':
    unittest.main()
