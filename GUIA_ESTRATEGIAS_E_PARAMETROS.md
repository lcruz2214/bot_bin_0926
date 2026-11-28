# Guia Completo de Estratégias de Negócio e Parâmetros

Este guia explica como funciona cada uma das **5 estratégias de negócio** disponíveis no bot, quais parâmetros são pertinentes a cada uma e como configurá-los para os timeframes disponíveis (**`1h`**, **`2h`**, **`4h`** e **`1d`**).

---

## 1. Como funciona o fluxo do Bot

1. **Escolha da Estratégia:** No painel **Estratégia de Negócio**, selecione uma das 5 estratégias. O menu de parâmetros permanece recolhido até você clicar em **⚙️ Abrir Parâmetros & Risco**, exibindo apenas os campos pertinentes à estratégia selecionada.
2. **Otimização Automática por Timeframe:** Ao clicar em **✨ Otimizar TF** (ou trocar de estratégia), o bot carrega automaticamente os parâmetros recomendados para o timeframe selecionado (`1h`, `2h`, `4h` ou `1d`).
3. **Entrada Inteligente (Trailing Buy):** Quando a condição da estratégia é atingida, o bot **arma** um *Trailing Buy* — ele acompanha a queda até encontrar um fundo (`P_mín`) e só executa a compra quando o preço repica `+Delta Trailing Buy (%)`.
4. **Saída Protetora (Trailing Stop):** Após comprar, o bot acompanha a máxima (`P_máx`) e sobe o Stop continuamente (`P_máx * (1 - Delta Trailing Stop)`). O Stop **nunca desce**.

---

## 2. As 5 Estratégias de Negócio

### 1. Reversão à Média (`rsi_bb_reversion`) — *Clássica*
- **Como funciona:** Compra quando o ativo entra em sobrevenda estatística (RSI baixo e/ou preço tocando/abaixo da Banda Inferior de Bollinger).
- **Melhor cenário:** Mercados laterais ou correções rápidas dentro de uma faixa de preço.
- **Parâmetros pertinentes:**
  - **Período RSI** (padrão `14`): Quantidade de candles para o cálculo do RSI.
  - **Limiar Sobrevenda RSI** (padrão `30.0`): Nível abaixo do qual o ativo é considerado barato/sobrevendido.
  - **Período BB** (padrão `20`) e **Desvio Padrão BB** (padrão `2.0`): Define a largura das Bandas de Bollinger.
  - **Gatilho de Ativação:**
    - `OR`: RSI <= Limiar **OU** Preço <= BB Inferior (mais operações).
    - `AND`: Exige **ambos** simultaneamente (mais seletivo/assertivo).
    - `RSI` ou `BB Inferior`: Usa apenas um dos dois indicadores.

---

### 2. Tendência Institucional (`ema_trend_pullback`) — *Alta Assertividade*
- **Como funciona:** Só opera a favor da tendência de alta confirmada (`EMA Rápida > EMA Lenta` e `EMA Lenta >= EMA Macro`). Exige força direcional medida pelo **ADX** (evitando mercados laterais sem direção) e aguarda um **pullback** (recuo saudável até a `EMA Rápida` com RSI aliviado) para entrar barato na retomada da alta.
- **Melhor cenário:** Tendências de alta consistentes em `1h`, `2h`, `4h` e `1d`.
- **Parâmetros pertinentes:**
  - **EMA Rápida** (padrão `20`): Média de curto prazo onde o preço costuma apoiar nos recuos.
  - **EMA Lenta** (padrão `50`): Confirma a tendência intermediária.
  - **EMA Macro** (padrão `200`): Filtro institucional de tendência de longo prazo.
  - **ADX Mínimo** (padrão `20`): Força mínima da tendência (valores entre `20` e `25` filtram lateralizações).
  - **Período RSI** (`14`) e **Limiar Sobrevenda/Pullback RSI** (recomendado `45.0`): Garante que a entrada ocorra após alívio do preço.

---

### 3. Momentum Confirmado (`macd_ema_momentum`) — *Alta Assertividade*
- **Como funciona:** Busca aceleração compradora com confirmação de fluxo financeiro. Exige que o preço esteja acima da **EMA Lenta (50)**, que o **MACD** esteja acima da linha de sinal com **Histograma positivo e crescente**, e que o **Volume** esteja acima da média dos últimos 20 candles.
- **Melhor cenário:** Início de movimentos direcionais fortes com entrada de volume institucional.
- **Parâmetros pertinentes:**
  - **EMA Lenta** (padrão `50`): Filtro de tendência principal.
  - **Fator de Volume Mínimo** (padrão `1.1x`): Volume atual deve ser pelo menos `1.1x` a média de 20 candles.
  - **Período RSI** (`14`): Usado para evitar entradas quando o ativo já está esticado acima da sobrecompra (`70`).

---

### 4. Rompimento de Volatilidade (`bb_squeeze_breakout`) — *Alta Assertividade*
- **Como funciona:** Identifica períodos de compressão de volatilidade (**Bollinger Squeeze**, quando as bandas ficam estreitas) seguidos por um rompimento comprador acima da **BB Média** com **RSI em zona de força (50 a 70)** e **Volume acima da média**.
- **Melhor cenário:** Saída de consolidações prolongadas antes de grandes expansões de preço.
- **Parâmetros pertinentes:**
  - **Período BB** (`20`) e **Desvio Padrão BB** (`2.0`): Medem a compressão e a média central de rompimento.
  - **Fator de Volume Mínimo** (padrão `1.15x`): Confirma que o rompimento tem força real.
  - **Período RSI** (`14`): Confirma momento comprador (`50 <= RSI <= 70`).

---

### 5. Confluência Tripla Pro (`triple_confluence_pro`) — *Máxima Assertividade*
- **Como funciona:** Estratégia mais seletiva do bot. Exige **3 camadas independentes** ao mesmo tempo:
  1. **Filtro Macro:** Preço sustentado próximo ou acima da `EMA Macro (200)` (evita comprar quedas livres estruturais).
  2. **Oscilador Duplo:** `RSI <= Limiar` **E** `Estocástico RSI %K <= 25` com cruzamento de alta (`%K > %D`), confirmando virada no fundo.
  3. **Desconto Estatístico:** Preço abaixo da `BB Média`, garantindo margem de valorização.
- **Melhor cenário:** Quem prioriza **alta taxa de acerto** com menos entradas e maior qualidade.
- **Parâmetros pertinentes:**
  - **EMA Macro** (`200`), **Período RSI** (`14`), **Limiar Sobrevenda RSI** (`38.0`), **Período BB** (`20`) e **Desvio Padrão BB** (`2.0`).

---

## 3. Parâmetros de Trailing e Gestão de Risco

| Parâmetro | O que faz | Valores recomendados por Timeframe |
| :--- | :--- | :--- |
| **Delta Trailing Buy (%)** | Subida mínima a partir da mínima (`P_mín`) para confirmar repique e comprar | `1h`: 0.8% \| `2h`: 1.0% \| `4h`: 1.2% \| `1d`: 1.8% |
| **Histerese Compra (%)** | Queda adicional mínima para reajustar o gatilho para baixo | `1h`: 0.3% \| `2h`: 0.4% \| `4h`: 0.5% \| `1d`: 0.7% |
| **Delta Trailing Stop (%)** | Recuo máximo a partir da máxima (`P_máx`) antes de vender | `1h`: 2.0% \| `2h`: 2.5% \| `4h`: 3.5% \| `1d`: 5.5% |
| **Histerese Venda (%)** | Avanço mínimo da máxima para elevar o Stop | `1h`: 0.4% \| `2h`: 0.5% \| `4h`: 0.6% \| `1d`: 1.0% |
| **Ordem Inicial (USDT)** | Valor da 1ª entrada na posição | Ex: `$50` |
| **Máx. por Entrada (USDT)** | Teto máximo de qualquer entrada individual | Ex: `$150` |
| **Máx. Entradas** | Limite de compras escalonadas na mesma posição | Ex: `3` a `5` |
| **Máx. no Ativo (USDT)** | Exposição financeira máxima por moeda | Ex: `$250` |
| **Capital Máx. Total (USDT)** | Teto global somando todas as moedas abertas | Ex: `$1000` |
| **Multiplicador de Entrada** | Fator de escala para novas entradas se o preço cair | Ex: `1.25` (1.0 = tamanho fixo) |
| **Queda Mínima p/ Nova Entrada (%)** | Queda necessária abaixo do preço médio para liberar nova compra | `1h`: 2.5% \| `2h`: 3.0% \| `4h`: 4.0% \| `1d`: 6.0% |
