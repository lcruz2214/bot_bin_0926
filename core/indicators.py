import numpy as np
import pandas as pd
from typing import Dict, Any, List, Optional

class TechnicalIndicators:
    @staticmethod
    def calculate_wilder_rsi(close_prices: pd.Series, period: int = 14) -> pd.Series:
        """
        Calcula o RSI utilizando exatamente a suavização exponencial de J. Welles Wilder,
        idêntico ao cálculo oficial da Binance e TradingView.
        """
        if len(close_prices) < period + 1:
            return pd.Series(index=close_prices.index, dtype=float)

        delta = close_prices.diff()
        gain = delta.where(delta > 0, 0.0)
        loss = -delta.where(delta < 0, 0.0)

        # Primeiro valor: média simples dos primeiros 'period' períodos
        avg_gain = pd.Series(index=close_prices.index, dtype=float)
        avg_loss = pd.Series(index=close_prices.index, dtype=float)

        # Média inicial
        first_gain_avg = gain.iloc[1:period + 1].mean()
        first_loss_avg = loss.iloc[1:period + 1].mean()
        
        avg_gain.iloc[period] = first_gain_avg
        avg_loss.iloc[period] = first_loss_avg

        # Suavização de Wilder: (Prev_Avg * (period - 1) + Current) / period
        gain_vals = gain.values
        loss_vals = loss.values
        avg_g_vals = np.full(len(close_prices), np.nan)
        avg_l_vals = np.full(len(close_prices), np.nan)

        avg_g_vals[period] = first_gain_avg
        avg_l_vals[period] = first_loss_avg

        for i in range(period + 1, len(close_prices)):
            avg_g_vals[i] = (avg_g_vals[i - 1] * (period - 1) + gain_vals[i]) / period
            avg_l_vals[i] = (avg_l_vals[i - 1] * (period - 1) + loss_vals[i]) / period

        rs = np.divide(
            avg_g_vals,
            avg_l_vals,
            out=np.zeros_like(avg_g_vals),
            where=avg_l_vals != 0
        )
        
        rsi = np.where(
            avg_l_vals == 0,
            100.0,
            np.where(avg_g_vals == 0, 0.0, 100.0 - (100.0 / (1.0 + rs)))
        )

        return pd.Series(rsi, index=close_prices.index)

    @staticmethod
    def calculate_bollinger_bands(close_prices: pd.Series, period: int = 20, num_std: float = 2.0) -> Dict[str, pd.Series]:
        """
        Calcula as Bandas de Bollinger padrão da Binance (SMA 20 e 2 desvios padrão).
        """
        if len(close_prices) < period:
            nan_s = pd.Series(index=close_prices.index, dtype=float)
            return {"upper": nan_s, "middle": nan_s, "lower": nan_s}

        # SMA da Binance/TradingView
        middle = close_prices.rolling(window=period).mean()
        # Desvio padrão populacional (ddof=0) correspondente a Pine Script ta.stdev / Binance
        std = close_prices.rolling(window=period).std(ddof=0)
        upper = middle + (std * num_std)
        lower = middle - (std * num_std)

        return {
            "upper": upper,
            "middle": middle,
            "lower": lower
        }

    @staticmethod
    def calculate_ema(close_prices: pd.Series, period: int) -> pd.Series:
        """Calcula Média Móvel Exponencial (EMA)."""
        if len(close_prices) < 2:
            return pd.Series(index=close_prices.index, dtype=float)
        return close_prices.ewm(span=period, adjust=False).mean()

    @staticmethod
    def calculate_macd(close_prices: pd.Series, fast: int = 12, slow: int = 26, signal: int = 9) -> Dict[str, pd.Series]:
        """Calcula MACD, Linha de Sinal e Histograma."""
        if len(close_prices) < slow:
            nan_s = pd.Series(index=close_prices.index, dtype=float)
            return {"macd": nan_s, "signal": nan_s, "hist": nan_s}
        ema_fast = close_prices.ewm(span=fast, adjust=False).mean()
        ema_slow = close_prices.ewm(span=slow, adjust=False).mean()
        macd_line = ema_fast - ema_slow
        signal_line = macd_line.ewm(span=signal, adjust=False).mean()
        hist = macd_line - signal_line
        return {"macd": macd_line, "signal": signal_line, "hist": hist}

    @staticmethod
    def calculate_adx(df: pd.DataFrame, period: int = 14) -> pd.Series:
        """Calcula o ADX (Average Directional Index) usando suavização de Wilder."""
        if len(df) < period * 2 or not {"high", "low", "close"}.issubset(df.columns):
            return pd.Series(index=df.index, dtype=float)

        high = df["high"].astype(float)
        low = df["low"].astype(float)
        close = df["close"].astype(float)

        prev_close = close.shift(1)
        tr = pd.concat([
            (high - low),
            (high - prev_close).abs(),
            (low - prev_close).abs()
        ], axis=1).max(axis=1)

        up_move = high.diff()
        down_move = -low.diff()

        plus_dm = np.where((up_move > down_move) & (up_move > 0), up_move, 0.0)
        minus_dm = np.where((down_move > up_move) & (down_move > 0), down_move, 0.0)

        atr = pd.Series(tr, index=df.index).ewm(alpha=1.0 / period, adjust=False).mean()
        plus_di = 100.0 * pd.Series(plus_dm, index=df.index).ewm(alpha=1.0 / period, adjust=False).mean() / atr.replace(0, np.nan)
        minus_di = 100.0 * pd.Series(minus_dm, index=df.index).ewm(alpha=1.0 / period, adjust=False).mean() / atr.replace(0, np.nan)

        dx = 100.0 * (plus_di - minus_di).abs() / (plus_di + minus_di).replace(0, np.nan)
        adx = dx.ewm(alpha=1.0 / period, adjust=False).mean()
        return adx

    @staticmethod
    def calculate_stoch_rsi(rsi_series: pd.Series, period: int = 14, smooth_k: int = 3, smooth_d: int = 3) -> Dict[str, pd.Series]:
        """Calcula o Estocástico RSI (%K e %D)."""
        if len(rsi_series.dropna()) < period:
            nan_s = pd.Series(index=rsi_series.index, dtype=float)
            return {"k": nan_s, "d": nan_s}
        min_rsi = rsi_series.rolling(window=period).min()
        max_rsi = rsi_series.rolling(window=period).max()
        denom = (max_rsi - min_rsi).replace(0, np.nan)
        stoch = ((rsi_series - min_rsi) / denom) * 100.0
        k = stoch.rolling(window=smooth_k).mean()
        d = k.rolling(window=smooth_d).mean()
        return {"k": k, "d": d}

    @classmethod
    def compute_all(cls, df: pd.DataFrame, rsi_period: int = 14, bb_period: int = 20, bb_std: float = 2.0,
                    ema_fast_period: int = 20, ema_slow_period: int = 50, ema_macro_period: int = 200) -> pd.DataFrame:
        """
        Processa um DataFrame contendo coluna 'close' e adiciona as colunas dos indicadores.
        """
        if "close" not in df.columns or len(df) == 0:
            return df

        df = df.copy()
        df["close"] = df["close"].astype(float)
        
        df["rsi"] = cls.calculate_wilder_rsi(df["close"], period=rsi_period)
        
        bb = cls.calculate_bollinger_bands(df["close"], period=bb_period, num_std=bb_std)
        df["bb_upper"] = bb["upper"]
        df["bb_middle"] = bb["middle"]
        df["bb_lower"] = bb["lower"]
        df["bb_width_pct"] = ((df["bb_upper"] - df["bb_lower"]) / df["bb_middle"].replace(0, np.nan)) * 100.0

        df["ema_fast"] = cls.calculate_ema(df["close"], ema_fast_period)
        df["ema_slow"] = cls.calculate_ema(df["close"], ema_slow_period)
        df["ema_macro"] = cls.calculate_ema(df["close"], ema_macro_period)

        macd = cls.calculate_macd(df["close"])
        df["macd"] = macd["macd"]
        df["macd_signal"] = macd["signal"]
        df["macd_hist"] = macd["hist"]

        df["adx"] = cls.calculate_adx(df, period=14)

        stoch = cls.calculate_stoch_rsi(df["rsi"], period=rsi_period)
        df["stoch_rsi_k"] = stoch["k"]
        df["stoch_rsi_d"] = stoch["d"]

        if "volume" in df.columns:
            vol = df["volume"].astype(float)
            vol_sma = vol.rolling(window=20).mean().replace(0, np.nan)
            df["volume_ratio"] = vol / vol_sma
        else:
            df["volume_ratio"] = 1.0

        return df

    @classmethod
    def get_latest_indicators(cls, df: pd.DataFrame, rsi_period: int = 14, bb_period: int = 20, bb_std: float = 2.0,
                              ema_fast_period: int = 20, ema_slow_period: int = 50, ema_macro_period: int = 200) -> Dict[str, Optional[float]]:
        """
        Retorna os valores mais recentes dos indicadores calculados.
        """
        if len(df) < max(rsi_period + 1, bb_period):
            return {
                "rsi": None,
                "bb_upper": None,
                "bb_middle": None,
                "bb_lower": None,
                "bb_width_pct": None,
                "ema_fast": None,
                "ema_slow": None,
                "ema_macro": None,
                "macd": None,
                "macd_signal": None,
                "macd_hist": None,
                "prev_macd_hist": None,
                "adx": None,
                "stoch_rsi_k": None,
                "stoch_rsi_d": None,
                "volume_ratio": None,
                "close": float(df["close"].iloc[-1]) if len(df) > 0 and "close" in df else None
            }

        df_calc = cls.compute_all(
            df,
            rsi_period=rsi_period,
            bb_period=bb_period,
            bb_std=bb_std,
            ema_fast_period=ema_fast_period,
            ema_slow_period=ema_slow_period,
            ema_macro_period=ema_macro_period
        )
        last_row = df_calc.iloc[-1]
        prev_row = df_calc.iloc[-2] if len(df_calc) >= 2 else last_row

        def sanitize(val):
            return None if val is None or pd.isna(val) or np.isnan(val) else round(float(val), 4)

        return {
            "close": sanitize(last_row.get("close")),
            "rsi": sanitize(last_row.get("rsi")),
            "bb_upper": sanitize(last_row.get("bb_upper")),
            "bb_middle": sanitize(last_row.get("bb_middle")),
            "bb_lower": sanitize(last_row.get("bb_lower")),
            "bb_width_pct": sanitize(last_row.get("bb_width_pct")),
            "ema_fast": sanitize(last_row.get("ema_fast")),
            "ema_slow": sanitize(last_row.get("ema_slow")),
            "ema_macro": sanitize(last_row.get("ema_macro")),
            "macd": sanitize(last_row.get("macd")),
            "macd_signal": sanitize(last_row.get("macd_signal")),
            "macd_hist": sanitize(last_row.get("macd_hist")),
            "prev_macd_hist": sanitize(prev_row.get("macd_hist")),
            "adx": sanitize(last_row.get("adx")),
            "stoch_rsi_k": sanitize(last_row.get("stoch_rsi_k")),
            "stoch_rsi_d": sanitize(last_row.get("stoch_rsi_d")),
            "volume_ratio": sanitize(last_row.get("volume_ratio"))
        }
