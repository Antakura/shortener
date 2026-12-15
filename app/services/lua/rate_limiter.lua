local limit = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local time_now = tonumber(ARGV[3])
local request_uid = ARGV[4]

redis.call('ZREMRANGEBYSCORE', KEYS[1], 0, time_now - window)

if redis.call('ZCARD', KEYS[1]) < limit then
    redis.call('ZADD', KEYS[1], time_now, request_uid)
    redis.call('PEXPIRE', KEYS[1], window)
    return {1}
else
    local oldest = redis.call('ZRANGE', KEYS[1], 0, 0, 'WITHSCORES')
    local retry_after = tonumber(oldest[2]) + window - time_now
    return {0, retry_after}
end