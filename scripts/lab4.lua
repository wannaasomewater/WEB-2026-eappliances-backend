-- Скрипт для Redis: получение списка логинов по активным сессиям.
-- В нашей архитектуре ключ сессии имеет вид "session:<uuid>",
-- а значение (Hash) содержит данные пользователя (login, role).

local session_keys = redis.call('KEYS', 'session:*')
local active_users = {}

for i, key in ipairs(session_keys) do
    -- Достаем логин и роль из хэша сессии
    local user_data = redis.call('HMGET', key, 'login', 'role')
    local login = user_data[1]
    local role = user_data[2]
    
    -- Если логин найден, добавляем в итоговый список
    if login then
        table.insert(active_users, key .. " | login: " .. login .. " | role: " .. role)
    end
end

return active_users
