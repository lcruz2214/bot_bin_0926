import logging
from typing import Dict, Optional, Tuple, Any
from database.db_handler import db

logger = logging.getLogger(__name__)

STRATEGY_CATALOG: Dict[str, Dict[str, Any]] = {
    "rsi_bb_reversion": {
        "id": "rsi_bb_reversion",
        "name": "1. Reversão à Média (RSI + Bollinger)",
        "badge": "Clássica",
        "description": "Compra em sobrevenda estatística (RSI baixo e/ou toque na Banda Inferior de Bollinger) com Trailing Buy no repique.",
        "recommended_rsi_oversold": 30.0,
        "recommended_trigger": "or",
        "supports_timeframes": ["5m", "15m", "30m", "1h", "2h", "4h", "1d"],
    },
    "ema_trend_pullback": {
        "id": "ema_trend_pullback",
        "name": "2. Tendência Institucional (EMA 20/50/200 + ADX + Pullback)",
        "badge": "Alta Assertividade",
        "description": "Opera apenas a favor da tendência macro (EMA 20 > EMA 50 > EMA 200) com força direcional (ADX) e entrada no pullback até a EMA 20 + RSI.",
        "recommended_rsi_oversold": 45.0,
        "recommended_adx_min": 20.0,
        "supports_timeframes": ["5m", "15m", "30m", "1h", "2h", "4h", "1d"],
    },
    "macd_ema_momentum": {
        "id": "macd_ema_momentum",
        "name": "3. Momentum Confirmado (MACD + EMA 50 + Volume)",
        "badge": "Alta Assertividade",
        "description": "Combina preço acima da EMA 50, cruzamento positivo do MACD com histograma crescente e confirmação de volume acima da média.",
        "recommended_volume_factor": 1.1,
        "supports_timeframes": ["5m", "15m", "30m", "1h", "2h", "4h", "1d"],
    },
    "bb_squeeze_breakout": {
        "id": "bb_squeeze_breakout",
        "name": "4. Rompimento de Volatilidade (BB Squeeze + Volume + RSI)",
        "badge": "Alta Assertividade",
        "description": "Detecta compressão nas Bandas de Bollinger (Squeeze) seguida de rompimento comprador acima da média central com volume institucional.",
        "recommended_volume_factor": 1.15,
        "supports_timeframes": ["5m", "15m", "30m", "1h", "2h", "4h", "1d"],
    },
    "triple_confluence_pro": {
        "id": "triple_confluence_pro",
        "name": "5. Confluência Tripla Pro (EMA 200 + RSI + Stoch RSI + BB)",
        "badge": "Máxima Assertividade",
        "description": "Exige 3 camadas simultâneas: filtro macro na EMA 200, virada confirmada no fundo (Stoch RSI K > D + RSI) e preço descontado abaixo da BB Média.",
        "recommended_rsi_oversold": 38.0,
        "supports_timeframes": ["5m", "15m", "30m", "1h", "2h", "4h", "1d"],
    },
}

TIMEFRAME_RISK_PROFILES: Dict[str, Dict[str, float]] = {
    "5m":  {"trailing_buy_delta": 0.004, "buy_hysteresis": 0.002, "trailing_stop_delta": 0.008, "sell_hysteresis": 0.002, "drop_threshold_pct": 0.012},
    "15m": {"trailing_buy_delta": 0.005, "buy_hysteresis": 0.002, "trailing_stop_delta": 0.012, "sell_hysteresis": 0.003, "drop_threshold_pct": 0.015},
    "30m": {"trailing_buy_delta": 0.006, "buy_hysteresis": 0.003, "trailing_stop_delta": 0.015, "sell_hysteresis": 0.003, "drop_threshold_pct": 0.020},
    "1h":  {"trailing_buy_delta": 0.008, "buy_hysteresis": 0.003, "trailing_stop_delta": 0.020, "sell_hysteresis": 0.004, "drop_threshold_pct": 0.025},
    "2h":  {"trailing_buy_delta": 0.010, "buy_hysteresis": 0.004, "trailing_stop_delta": 0.025, "sell_hysteresis": 0.005, "drop_threshold_pct": 0.030},
    "4h":  {"trailing_buy_delta": 0.012, "buy_hysteresis": 0.005, "trailing_stop_delta": 0.035, "sell_hysteresis": 0.006, "drop_threshold_pct": 0.040},
    "1d":  {"trailing_buy_delta": 0.018, "buy_hysteresis": 0.007, "trailing_stop_delta": 0.055, "sell_hysteresis": 0.010, "drop_threshold_pct": 0.060},
}


def get_recommended_params_for_strategy(strategy_type: str, timeframe: str) -> Dict[str, Any]:
    """Retorna parâmetros recomendados adaptados à estratégia e ao timeframe escolhido."""
    tf = (timeframe or "5m").lower().strip()
    tf_profile = TIMEFRAME_RISK_PROFILES.get(tf, TIMEFRAME_RISK_PROFILES["5m"])
    strat = STRATEGY_CATALOG.get(strategy_type, STRATEGY_CATALOG["rsi_bb_reversion"])

    params: Dict[str, Any] = {
        "strategy_type": strat["id"],
        "timeframe": tf,
        "rsi_period": 14,
        "rsi_oversold": strat.get("recommended_rsi_oversold", 30.0),
        "rsi_overbought": 70.0,
        "bb_period": 20,
        "bb_std": 2.0,
        "activation_trigger": strat.get("recommended_trigger", "or"),
        "ema_fast_period": 20,
        "ema_slow_period": 50,
        "ema_macro_period": 200,
        "adx_min": strat.get("recommended_adx_min", 20.0),
        "volume_factor": strat.get("recommended_volume_factor", 1.1),
        **tf_profile,
    }
    return params


class StrategyEngine:
    """
    Motor da Estratégia Quantitativa (RF-RISCO, RF-ESTADO, RF-TRAIL, RF-EXPLAIN)
    Suporta 5 estratégias de negócio multi-timeframe com Trailing Buy, Trailing Stop e Modo Explicar.
    """

    def __init__(self, order_manager):
        self.order_manager = order_manager
        # Estado em memória de ordens ativas de trailing buy:
        # { "BTCUSDT": { "p_min": float, "initial_trigger_price": float, "p_buy": float, "order_id": int, "entry_number": int } }
        self.active_trailing_buys: Dict[str, Dict[str, Any]] = {}

    def check_activation_condition(self, price: float, indicators: Dict[str, Optional[float]], config: Dict[str, Any]) -> bool:
        """
        Verifica se a condição de ativação da estratégia configurada foi atendida:
        1. 'rsi_bb_reversion': Reversão à Média (RSI / BB Inferior)
        2. 'ema_trend_pullback': Tendência Institucional (EMA 20/50/200 + ADX + Pullback RSI)
        3. 'macd_ema_momentum': Momentum Confirmado (MACD + EMA 50 + Volume)
        4. 'bb_squeeze_breakout': Rompimento de Volatilidade (BB Squeeze + Volume + RSI)
        5. 'triple_confluence_pro': Confluência Tripla Pro (EMA 200 + RSI + Stoch RSI + BB)
        """
        if price is None:
            return False

        strategy_type = config.get("strategy_type", "rsi_bb_reversion")
        rsi = indicators.get("rsi")
        bb_lower = indicators.get("bb_lower")
        bb_middle = indicators.get("bb_middle")
        bb_width_pct = indicators.get("bb_width_pct")
        ema_fast = indicators.get("ema_fast")
        ema_slow = indicators.get("ema_slow")
        ema_macro = indicators.get("ema_macro")
        macd = indicators.get("macd")
        macd_signal = indicators.get("macd_signal")
        macd_hist = indicators.get("macd_hist")
        prev_macd_hist = indicators.get("prev_macd_hist")
        adx = indicators.get("adx")
        stoch_k = indicators.get("stoch_rsi_k")
        stoch_d = indicators.get("stoch_rsi_d")
        volume_ratio = indicators.get("volume_ratio")

        rsi_oversold = config.get("rsi_oversold", 30.0)
        rsi_overbought = config.get("rsi_overbought", 70.0)
        adx_min = config.get("adx_min", 20.0)
        volume_factor = config.get("volume_factor", 1.1)

        if strategy_type == "ema_trend_pullback":
            if ema_fast is None or ema_slow is None or rsi is None:
                return False
            trend_up = (ema_fast > ema_slow) and (ema_macro is None or ema_slow >= ema_macro * 0.995)
            strong_trend = (adx is None or adx >= adx_min)
            pullback_zone = (price <= ema_fast * 1.005) and (rsi <= rsi_oversold)
            return trend_up and strong_trend and pullback_zone

        elif strategy_type == "macd_ema_momentum":
            if ema_slow is None or macd is None or macd_signal is None or macd_hist is None:
                return False
            above_ema = price > ema_slow
            macd_bullish = (macd > macd_signal) and (macd_hist > 0) and (prev_macd_hist is None or macd_hist >= prev_macd_hist)
            vol_ok = (volume_ratio is None or volume_ratio >= volume_factor)
            rsi_ok = (rsi is None or rsi <= rsi_overbought)
            return above_ema and macd_bullish and vol_ok and rsi_ok

        elif strategy_type == "bb_squeeze_breakout":
            if bb_middle is None or bb_width_pct is None or rsi is None:
                return False
            tf = (config.get("timeframe") or "5m").lower()
            max_width = 7.0 if tf in ("4h", "1d") else 5.0
            squeeze_ok = bb_width_pct <= max_width
            breakout_ok = price > bb_middle and (50.0 <= rsi <= rsi_overbought)
            vol_ok = (volume_ratio is None or volume_ratio >= volume_factor)
            return squeeze_ok and breakout_ok and vol_ok

        elif strategy_type == "triple_confluence_pro":
            if rsi is None or stoch_k is None or stoch_d is None or bb_middle is None:
                return False
            macro_ok = (ema_macro is None or price >= ema_macro * 0.98)
            osc_ok = (rsi <= rsi_oversold) and (stoch_k <= 25.0) and (stoch_k > stoch_d)
            price_ok = price <= bb_middle
            return macro_ok and osc_ok and price_ok

        # Padrão: 'rsi_bb_reversion'
        trigger_mode = config.get("activation_trigger", "or")
        rsi_condition = (rsi is not None and rsi <= rsi_oversold)
        bb_condition = (bb_lower is not None and price <= bb_lower)

        if trigger_mode in ("or", "either", "both"):
            return rsi_condition or bb_condition
        elif trigger_mode == "rsi":
            return rsi_condition
        elif trigger_mode == "bb_lower":
            return bb_condition
        elif trigger_mode in ("and",):
            return rsi_condition and bb_condition
        return False

    def evaluate_tick(self, symbol: str, current_price: float, indicators: Dict[str, Optional[float]]):
        """
        Avalia o preço e indicadores em tempo real para um ativo.
        Controla transições de estado da posição e saídas mesmo se compras estiverem pausadas.
        """
        config = db.get_config(symbol)
        if not config or not config.get("is_bot_running", True):
            return

        # 1. Verifica se já existe uma posição aberta para este ativo
        open_position = db.get_open_position(symbol)

        if open_position:
            # Ativo comprado -> Gerenciar Trailing Stop e Saída (sempre ativo para proteção de capital)
            self._handle_trailing_stop(symbol, current_price, open_position, config)

            # Escalonamento de Entrada / Aumento Progressivo de Exposição (RF-RISCO-001 a 008)
            can_buy = config.get("can_buy", True)
            if can_buy:
                self._handle_scaling_entry(symbol, current_price, indicators, open_position, config)
            else:
                if symbol in self.active_trailing_buys:
                    self.cancel_trailing_buy(symbol)
        else:
            # Ativo sem posição aberta -> Gerenciar Condição de Entrada Inicial se compras permitidas
            can_buy = config.get("can_buy", True)
            if can_buy:
                self._handle_trailing_buy(symbol, current_price, indicators, config, entry_number=1)
            else:
                if symbol in self.active_trailing_buys:
                    self.cancel_trailing_buy(symbol)

    def _handle_scaling_entry(self, symbol: str, current_price: float, indicators: Dict[str, Optional[float]],
                              open_position: Dict[str, Any], config: Dict[str, Any]):
        """
        Gerencia entradas adicionais (Aumento Progressivo de Exposição / Escalonamento - RF-RISCO):
        - Exige queda mínima (RF-RISCO-007) em relação ao preço médio de entrada.
        - Respeita limite máximo de entradas (RF-RISCO-006).
        - Aplica multiplicador e limita pelo teto individual e teto por ativo (RF-RISCO-004/005).
        """
        current_entries = open_position.get("entry_count", 1)
        max_entries = config.get("max_entries_count", 5)

        # Se já atingiu a quantidade máxima de entradas permitidas, bloqueia (RF-RISCO-006)
        if current_entries >= max_entries:
            return

        drop_threshold_pct = config.get("drop_threshold_pct", 0.015)
        entry_price = open_position["entry_price"]

        # Calcula percentual de queda em relação ao preço médio
        drop_pct = (entry_price - current_price) / entry_price if entry_price > 0 else 0

        # Só avalia gatilho se o preço apresentar a queda mínima configurada (RF-RISCO-007)
        if drop_pct >= drop_threshold_pct:
            next_entry_number = current_entries + 1
            self._handle_trailing_buy(
                symbol, current_price, indicators, config,
                entry_number=next_entry_number,
                ref_price_for_scaling=entry_price
            )

    def _handle_trailing_buy(self, symbol: str, current_price: float, indicators: Dict[str, Optional[float]],
                             config: Dict[str, Any], entry_number: int = 1, ref_price_for_scaling: float = None):
        """
        Mecânica de Trailing Buy com persistência de estado (RF-TRAIL-001):
        - Ativação por sobrevenda.
        - Cálculo de volume escalonado (Aumento Progressivo de Exposição).
        - Trava de limite máximo por entrada (RF-RISCO-004).
        - Reajuste por histerese se o preço continuar caindo.
        - Disparo de compra no repique (P_atual >= P_buy).
        """
        trailing_buy_delta = config.get("trailing_buy_delta", 0.005)
        buy_hysteresis = config.get("buy_hysteresis", 0.002)
        base_order_usdt = config.get("base_order_usdt", 50.0)
        drop_multiplier = config.get("drop_multiplier", 1.25)
        max_order_amount = config.get("max_order_amount_usdt", 150.0)

        # Cálculo do valor da entrada com multiplicador de escala (RF-RISCO-003)
        multiplier_factor = drop_multiplier ** (entry_number - 1)
        calculated_amount = base_order_usdt * multiplier_factor
        # Aplica teto máximo por entrada (RF-RISCO-004)
        target_amount_usdt = min(calculated_amount, max_order_amount)

        tb_state = self.active_trailing_buys.get(symbol)

        # Se ainda não existe ordem de Trailing Buy ativa para este símbolo
        if not tb_state:
            # Verifica condição de ativação (RSI / BB Inferior)
            if self.check_activation_condition(current_price, indicators, config):
                p_min = current_price
                p_buy = p_min * (1.0 + trailing_buy_delta)
                qty = target_amount_usdt / p_buy

                # Cria ordem virtual no banco
                order = self.order_manager.create_virtual_order(
                    symbol=symbol,
                    order_type="TRAILING_BUY",
                    side="BUY",
                    trigger_price=p_buy,
                    reference_price=p_min,
                    quantity=qty,
                    usdt_amount=target_amount_usdt,
                    notes=f"Trailing Buy #{entry_number} armado: RSI={indicators.get('rsi')}, BB_Low={indicators.get('bb_lower')}"
                )

                # Persiste estado do Trailing Buy no banco (RF-TRAIL-001)
                db.save_trailing_state(
                    symbol=symbol,
                    trailing_type="BUY",
                    reference_price=p_min,
                    trigger_price=p_buy,
                    delta=trailing_buy_delta,
                    hysteresis=buy_hysteresis,
                    allocated_usdt=target_amount_usdt,
                    entry_count=entry_number,
                    initial_trigger_price=current_price,
                    order_id=order["id"] if order else None
                )

                self.active_trailing_buys[symbol] = {
                    "p_min": p_min,
                    "initial_trigger_price": current_price,
                    "p_buy": p_buy,
                    "order_id": order["id"] if order else None,
                    "allocated_usdt": target_amount_usdt,
                    "entry_number": entry_number
                }

                logger.info(
                    f"[{symbol}] Trailing Buy #{entry_number} ARMADO! P_min={p_min:.4f}, "
                    f"P_buy={p_buy:.4f} (+{trailing_buy_delta*100:.2f}%), Alocação=${target_amount_usdt:.2f}"
                )
            return

        # Já existe Trailing Buy ativo:
        p_min = tb_state["p_min"]
        p_buy = tb_state["p_buy"]
        order_id = tb_state["order_id"]
        current_entry_num = tb_state.get("entry_number", entry_number)

        # CENÁRIO 1: O preço continua caindo abaixo de P_min
        if current_price < p_min:
            rel_distance = (p_buy - current_price) / current_price if current_price > 0 else 0

            # Lógica de Histerese: só ajusta se a distância for maior ou igual à histerese
            if rel_distance >= buy_hysteresis:
                new_p_min = current_price
                new_p_buy = new_p_min * (1.0 + trailing_buy_delta)
                new_qty = target_amount_usdt / new_p_buy

                tb_state["p_min"] = new_p_min
                tb_state["p_buy"] = new_p_buy
                tb_state["allocated_usdt"] = target_amount_usdt

                # Atualiza ordem no banco
                if order_id:
                    self.order_manager.update_virtual_order(
                        order_id=order_id,
                        trigger_price=new_p_buy,
                        reference_price=new_p_min,
                        quantity=new_qty,
                        usdt_amount=target_amount_usdt,
                        notes=f"Histerese aplicada. Novo P_min={new_p_min:.4f}"
                    )

                # Atualiza persistência do Trailing State (RF-TRAIL-004)
                db.save_trailing_state(
                    symbol=symbol,
                    trailing_type="BUY",
                    reference_price=new_p_min,
                    trigger_price=new_p_buy,
                    delta=trailing_buy_delta,
                    hysteresis=buy_hysteresis,
                    allocated_usdt=target_amount_usdt,
                    entry_count=current_entry_num,
                    order_id=order_id
                )

                logger.info(
                    f"[{symbol}] Trailing Buy #{current_entry_num} REAJUSTADO para baixo: "
                    f"Novo P_min={new_p_min:.4f}, Novo P_buy={new_p_buy:.4f}"
                )

        # CENÁRIO 2: O preço repicou e bateu ou superou o gatilho P_buy -> EXECUTAR COMPRA
        elif current_price >= p_buy:
            logger.info(
                f"[{symbol}] DISPARO DE COMPRA #{current_entry_num}! Preço={current_price:.4f} >= P_buy={p_buy:.4f}. Executando..."
            )
            allocated_usdt = tb_state.get("allocated_usdt", target_amount_usdt)
            qty = allocated_usdt / current_price

            success = self.order_manager.execute_simulated_buy(
                symbol=symbol,
                buy_price=current_price,
                quantity=qty,
                usdt_amount=allocated_usdt,
                order_id=order_id,
                config=config,
                entry_number=current_entry_num
            )

            # Limpa estado de Trailing Buy ativo em memória e no banco
            self.active_trailing_buys.pop(symbol, None)
            db.clear_trailing_state(symbol)

    def _handle_trailing_stop(self, symbol: str, current_price: float, position: Dict[str, Any], config: Dict[str, Any]):
        """
        Mecânica de Trailing Stop (RF-TRAIL-002 / 003):
        - Rastreia máximas P_max.
        - Eleva Stop P_stop = P_max * (1 - delta) respeitando histerese.
        - Stop NUNCA retrocede: novo_stop >= stop_anterior.
        - Disparo imediato se P_atual <= P_stop.
        """
        trailing_stop_delta = config.get("trailing_stop_delta", 0.010)
        sell_hysteresis = config.get("sell_hysteresis", 0.002)

        entry_price = position["entry_price"]
        current_stop = position["trailing_stop_price"]
        highest_price = max(position.get("highest_price", entry_price), current_price)

        # 1. Checa condição de saída por Stop
        if current_price <= current_stop:
            reason = "TRAILING_STOP_TRIGGERED" if current_stop > entry_price else "STOP_LOSS_EXIT"
            logger.info(
                f"[{symbol}] DISPARO DE SAÍDA ({reason})! Preço={current_price:.4f} <= Stop={current_stop:.4f}. Fechando posição..."
            )
            self.order_manager.execute_simulated_sell(
                symbol=symbol,
                exit_price=current_price,
                exit_reason=reason
            )
            return

        # 2. Rastreamento e elevação do stop se o preço renovar máxima
        new_stop = highest_price * (1.0 - trailing_stop_delta)

        # Trava estrita: o stop NUNCA pode diminuir (RF-TRAIL-003)
        if new_stop > current_stop:
            advance_pct = (new_stop - current_stop) / current_stop if current_stop > 0 else 0
            if advance_pct >= sell_hysteresis:
                db.update_position_price(symbol, current_price, new_trailing_stop=new_stop)
                self.order_manager.notify_stop_updated(symbol, current_price, new_stop, highest_price)

                # Persiste estado do Trailing Stop (RF-TRAIL-002)
                db.save_trailing_state(
                    symbol=symbol,
                    trailing_type="STOP",
                    reference_price=highest_price,
                    trigger_price=new_stop,
                    delta=trailing_stop_delta,
                    hysteresis=sell_hysteresis
                )

                logger.info(
                    f"[{symbol}] Trailing Stop ELEVADO para {new_stop:.4f} (Máxima={highest_price:.4f}, +{advance_pct*100:.2f}%)"
                )
            else:
                db.update_position_price(symbol, current_price)
        else:
            db.update_position_price(symbol, current_price)

    def cancel_trailing_buy(self, symbol: str):
        """Cancela ordem de trailing buy ativa e limpa persistência."""
        if symbol in self.active_trailing_buys:
            order_id = self.active_trailing_buys[symbol].get("order_id")
            if order_id:
                self.order_manager.update_virtual_order(order_id, status="CANCELLED")
            self.active_trailing_buys.pop(symbol, None)
            db.clear_trailing_state(symbol)
            logger.info(f"[{symbol}] Ordem de Trailing Buy cancelada.")

    # ==========================================
    # MODO EXPLICAR (RF-EXPLAIN-001 a 004)
    # ==========================================
    def explain_decision(self, symbol: str, current_price: float = None, indicators: Dict[str, Optional[float]] = None) -> Dict[str, Any]:
        """
        Retorna explicação clara em linguagem humana do motivo da decisão atual sem alterar lógica (RF-EXPLAIN-001 a 004).
        """
        sym = symbol.upper().strip()
        config = db.get_config(sym)
        pos = db.get_open_position(sym)
        tb_state = self.active_trailing_buys.get(sym)
        op_status = db.get_operational_status()

        rsi = indicators.get("rsi") if indicators else None
        bb_lower = indicators.get("bb_lower") if indicators else None
        bb_upper = indicators.get("bb_upper") if indicators else None
        rsi_limit = config.get("rsi_oversold", 30.0)
        trigger_mode = config.get("activation_trigger", "or")

        explanation = {
            "symbol": sym,
            "operational_status": op_status["status"],
            "has_open_position": pos is not None,
            "has_active_trailing_buy": tb_state is not None,
            "current_price": current_price,
            "rsi": rsi,
            "bb_lower": bb_lower,
            "summary": "",
            "details": []
        }

        # 1. Se em estado de emergência ou modo seguro
        if not op_status["can_operate"] or not op_status["can_buy"]:
            explanation["summary"] = f"Operação bloqueada pela hierarquia de segurança: {op_status['label']}."
            explanation["details"].append(f"Motivo operacional: {op_status['status']} ativo.")
            return explanation

        # 2. Se existe posição aberta
        if pos:
            entry = pos["entry_price"]
            stop = pos["trailing_stop_price"]
            highest = pos.get("highest_price", entry)
            pnl_pct = pos.get("unrealized_pnl_pct", 0.0)
            entry_count = pos.get("entry_count", 1)
            max_entries = config.get("max_entries_count", 5)

            explanation["summary"] = (
                f"Posição em monitoramento de saída (Trailing Stop). Posição aberta #{entry_count} "
                f"com PnL de {pnl_pct:+.2f}%. Stop posicionado em ${stop:.4f} (Máxima: ${highest:.4f})."
            )
            explanation["details"].append(f"Preço de entrada médio: ${entry:.4f}.")
            explanation["details"].append(f"Distância para o Stop: {((current_price - stop) / current_price * 100):.2f}%" if current_price else "-")

            if entry_count < max_entries:
                drop_needed = config.get("drop_threshold_pct", 0.015)
                current_drop = (entry - current_price) / entry if (current_price and entry > 0) else 0
                if current_drop >= drop_needed:
                    explanation["details"].append(
                        f"Condição de escalonamento (#{entry_count+1}): Queda de {current_drop*100:.2f}% atingiu o limiar mínimo de {drop_needed*100:.2f}%."
                    )
                else:
                    explanation["details"].append(
                        f"Escalonamento #{entry_count+1} aguardando queda mínima de {drop_needed*100:.2f}% (queda atual: {current_drop*100:.2f}%)."
                    )
            else:
                explanation["details"].append(f"Limite máximo de entradas ({max_entries}) já atingido. Nenhuma nova compra autorizada.")
            return explanation

        # 3. Se existe Trailing Buy armado
        if tb_state:
            p_min = tb_state["p_min"]
            p_buy = tb_state["p_buy"]
            entry_num = tb_state.get("entry_number", 1)
            explanation["summary"] = (
                f"Trailing Buy #{entry_num} armado e monitorando repique. "
                f"Mínima rastreada (P_min): ${p_min:.4f}. Gatilho de disparo (P_buy): ${p_buy:.4f}."
            )
            if current_price:
                dist = (p_buy - current_price) / current_price * 100
                explanation["details"].append(f"Preço atual ${current_price:.4f} está a {dist:.2f}% do gatilho de compra.")
            return explanation

        # 4. Sem posição e sem trailing buy armado
        if not config.get("can_buy", True):
            explanation["summary"] = f"Compras para o par {sym} estão desativadas pelo usuário no Gerenciador de Pares."
            explanation["details"].append(f"Gatilho de compra inativo para {sym}: 'can_buy' está desativado na configuração.")
            return explanation

        strategy_type = config.get("strategy_type", "rsi_bb_reversion")
        strat_meta = STRATEGY_CATALOG.get(strategy_type, STRATEGY_CATALOG["rsi_bb_reversion"])
        explanation["strategy_type"] = strategy_type
        explanation["strategy_name"] = strat_meta["name"]

        cp_str = f"{current_price:.4f}" if current_price is not None else "-"
        rsi_str = f"{rsi:.2f}" if rsi is not None else "-"

        if strategy_type == "ema_trend_pullback":
            ef = indicators.get("ema_fast") if indicators else None
            es = indicators.get("ema_slow") if indicators else None
            em = indicators.get("ema_macro") if indicators else None
            adx = indicators.get("adx") if indicators else None
            adx_min = config.get("adx_min", 20.0)
            explanation["summary"] = f"[{strat_meta['name']}] Aguardando pullback em tendência de alta (EMA20 > EMA50, ADX >= {adx_min}, RSI <= {rsi_limit})."
            explanation["details"].append(f"EMA Rápida / Lenta / Macro: {ef or '-'} / {es or '-'} / {em or '-'}")
            explanation["details"].append(f"ADX atual: {adx if adx is not None else '-'} (Mínimo: {adx_min})")
            explanation["details"].append(f"Preço: ${cp_str} | RSI: {rsi_str} (Limiar pullback: <= {rsi_limit})")
            return explanation

        if strategy_type == "macd_ema_momentum":
            es = indicators.get("ema_slow") if indicators else None
            macd = indicators.get("macd") if indicators else None
            sig = indicators.get("macd_signal") if indicators else None
            hist = indicators.get("macd_hist") if indicators else None
            vr = indicators.get("volume_ratio") if indicators else None
            vf = config.get("volume_factor", 1.1)
            explanation["summary"] = f"[{strat_meta['name']}] Aguardando momentum comprador (Preço > EMA50, MACD > Sinal, Volume >= {vf}x)."
            explanation["details"].append(f"Preço: ${cp_str} vs EMA50: ${es or '-'}")
            explanation["details"].append(f"MACD: {macd or '-'} | Sinal: {sig or '-'} | Histograma: {hist or '-'}")
            explanation["details"].append(f"Volume Relativo: {vr or '-'}x (Mínimo: {vf}x) | RSI: {rsi_str}")
            return explanation

        if strategy_type == "bb_squeeze_breakout":
            bb_mid = indicators.get("bb_middle") if indicators else None
            bb_w = indicators.get("bb_width_pct") if indicators else None
            vr = indicators.get("volume_ratio") if indicators else None
            vf = config.get("volume_factor", 1.15)
            explanation["summary"] = f"[{strat_meta['name']}] Aguardando rompimento de compressão BB (Preço > BB Média, RSI >= 50, Volume >= {vf}x)."
            explanation["details"].append(f"Largura BB: {bb_w or '-'}% | Preço: ${cp_str} vs BB Média: ${bb_mid or '-'}")
            explanation["details"].append(f"RSI: {rsi_str} (Zona força: 50-{config.get('rsi_overbought', 70.0)}) | Volume: {vr or '-'}x")
            return explanation

        if strategy_type == "triple_confluence_pro":
            em = indicators.get("ema_macro") if indicators else None
            bb_mid = indicators.get("bb_middle") if indicators else None
            sk = indicators.get("stoch_rsi_k") if indicators else None
            sd = indicators.get("stoch_rsi_d") if indicators else None
            explanation["summary"] = f"[{strat_meta['name']}] Aguardando confluência tripla (EMA200, RSI <= {rsi_limit}, Stoch RSI K > D <= 25, Preço <= BB Média)."
            explanation["details"].append(f"Preço: ${cp_str} vs EMA200: ${em or '-'} | BB Média: ${bb_mid or '-'}")
            explanation["details"].append(f"RSI: {rsi_str} (<= {rsi_limit}) | Stoch RSI K/D: {sk or '-'} / {sd or '-'}")
            return explanation

        rsi_met = (rsi is not None and rsi <= rsi_limit)
        bb_met = (bb_lower is not None and current_price is not None and current_price <= bb_lower)

        if trigger_mode == "or":
            condition_text = f"RSI <= {rsi_limit} OU Preço <= Banda Inferior"
        elif trigger_mode == "and":
            condition_text = f"RSI <= {rsi_limit} E Preço <= Banda Inferior simultaneamente"
        elif trigger_mode == "rsi":
            condition_text = f"RSI <= {rsi_limit}"
        else:
            condition_text = "Preço <= Banda Inferior"

        explanation["summary"] = f"Aguardando gatilho de sobrevenda ({condition_text})."
        bb_str = f"{bb_lower:.4f}" if bb_lower is not None else "-"
        explanation["details"].append(f"RSI atual: {rsi_str} (Limiar de sobrevenda: {rsi_limit}) -> {'ATENDIDO' if rsi_met else 'NÃO atingido'}")
        explanation["details"].append(
            f"Preço atual: ${cp_str} vs Banda Inferior: ${bb_str} -> {'ATENDIDO' if bb_met else 'NÃO atingido'}"
        )

        return explanation
