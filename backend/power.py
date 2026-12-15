"""枪口和在充订单共用同一套电参曲线。"""


def telemetry(rating, soc):
    if soc is None:
        return dict(livePowerKw=0.0, voltageV=0, currentA=0.0)
    if rating == 7:
        power, voltage = 6.6, 220.0
    else:
        if soc < 55:
            power = 145.0 + (55 - soc) * 0.8
        elif soc < 80:
            power = 95.0 + (80 - soc) * 2.0
        else:
            power = max(12.0, 24.0 + (99 - soc) * 3.5)
        power = min(rating, round(power, 1))
        voltage = round(640.0 + soc * 1.1, 1)
    return dict(livePowerKw=power, voltageV=voltage, currentA=round(power * 1000 / voltage, 1))


def gun_view(gun):
    return dict(gun, **telemetry(gun["powerKw"], gun["currentSoc"]))


def power_summary(rows, live_key, rated_key):
    live = round(sum(row[live_key] for row in rows), 1)
    rated = sum(row[rated_key] for row in rows)
    return dict(totalLivePowerKw=live, ratedCapacityKw=rated,
                loadPercent=round(live / rated * 100, 1) if rated else 0.0)
