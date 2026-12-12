-- returns {1} when allowed, {0, time_to_successful_request} when rejected
local time_now = tonumber(ARGV[1])
local window = tonumber(ARGV[2])
local limit = tonumber(ARGV[3])
local request_uid = ARGV[4]
local key = KEYS[1]

redis.call('ZREMRANGEBYSCORE', key, '-inf', time_now - window)

if redis.call('ZCARD', key) < limit then
    redis.call('ZADD', key, time_now, request_uid)
    redis.call('PEXPIRE', key, window)
    return { 1 }
else
    local oldest = redis.call('ZRANGE', key, 0, 0, 'WITHSCORES')
    local retry_after = tonumber(oldest[2]) + window - time_now
    return { 0, math.max(1000, retry_after) }
end
