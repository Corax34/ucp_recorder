local fixes=require('code/fixes')
local unpack=table.unpack or unpack
local M={}

-- The mouse callback draws destinations before handling selection input.
-- Its early deselect tail has already restored the caller's stack.
local sites={
  {'World mouse early deselection',
    'E9 ? ? ? ? 39 1D ? ? ? ? 0F 85 ? ? ? ? A1 ? ? ? ? 8B CE 2B 0D ? ? ? ? 55 83 F9 46',
    5,'return',5,true,'tail'},
  {'World mouse selection',
    '8B 0D ? ? ? ? 85 C9 BE 6B 00 00 00 8D 5E D2 74 0A 83 F9 03 74 05 83 F9 02 75 69 '
      ..string.rep('? ',0x91)..'83 B8 ? ? ? ? 00 74 08 85 FF 0F 84 ? ? ? ?',
    6,'taken',0xbe,true},
  {'Troop type selection',
    '8B 44 24 04 83 F8 14 56 C7 05 ? ? ? ? 01 00 00 00 7D 2F 8B 04 85 ? ? ? ?',
    7,'return'},
  {'Troop targeting controls',
    '57 33 FF 39 3D ? ? ? ? 0F 85 ? ? ? ? 39 3D ? ? ? ? 0F 85 ? ? ? ? A1 ? ? ? ? 8B C8 69 C9 F4 39 00 00',
    9,'return'},
  {'Group assignment',
    '8B 74 24 64 83 C6 D0 56 B9 ? ? ? ? E8 ? ? ? ? 57 56 B9 ? ? ? ? E8 ? ? ? ? E9 ? ? ? ?',
    7,'taken',35,true},
  {'Group recall',
    'B9 ? ? ? ? E8 ? ? ? ? 56 B9 ? ? ? ? E8 ? ? ? ? 39 1D ? ? ? ? 0F 8E ? ? ? ? A1 ? ? ? ? 83 F8 3D',
    5,'taken',33,true},
  {'Toolbar status selection reset',
    'B9 ? ? ? ? E8 ? ? ? ? B9 ? ? ? ? E8 ? ? ? ? 6A 00 6A 10 B9 ? ? ? ? 89 35 ? ? ? ? E8 ? ? ? ?',
    5,'taken',20},
  {'Toolbar build selection reset',
    'B9 ? ? ? ? E8 ? ? ? ? B9 ? ? ? ? E8 ? ? ? ? 6A 00 6A 0E B9 ? ? ? ? 89 35 ? ? ? ? E8 ? ? ? ?',
    5,'taken',20},
  {'Build view selection count reset',
    '89 ? 85 ? ? ? ? ? 6A 14 E8 ? ? ? ? 83 C4 08 B9 ? ? ? ? C7 05 ? ? ? ? 01 00 00 00',
    7},
  {'Toolbar selection flag set',
    '89 3D ? ? ? ? 5F 5E 5B C3 5D 5F 5E 89 1D ? ? ? ? 5B C3',
    6},
  {'Toolbar selection flag clear',
    '89 1D ? ? ? ? 5B C3 90 ? ? 44 00 ? ? 44 00 ? ? 44 00',
    6},
}

function M.install(engine)
  local resolved={}
  for _,spec in ipairs(sites) do
    local name,pattern,size,patch,skip,relative,kind=unpack(spec)
    local ok,site=pcall(function()
      local address=assert(core.AOBScan(pattern),'Native input site not found')
      local target=skip and address+skip
      if relative then target=target+core.readInteger(target-4) end
      return {address=address,bytes=core.readBytes(address,size),kind=kind,patch=patch,target=target,
        requiredMode=2,loading=engine.pathOverride}
    end)
    if ok then resolved[#resolved+1]=site
    else
      local reason=tostring(site)
      log(ERROR,'Replay '..name..' guard is off: '..(reason:match('^[^\r\n]+') or reason))
    end
  end
  fixes.install(resolved,engine.offlineFlag,engine.base+0x618)
end
return M
