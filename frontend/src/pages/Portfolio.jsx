import { useState, useEffect, useCallback } from 'react';
import { Link } from 'react-router-dom';
import { getHoldings, getPortfolioStatus } from '../services/api';
import './Portfolio.css';

const TOKEN_KEY = 'portfolioAccessToken';

// ---- 포맷 유틸 (토스 API 금액/비율은 문자열 decimal) ----

const toNum = (v) => (v === null || v === undefined || v === '' ? null : Number(v));

const formatMoney = (v, currency) => {
  const n = toNum(v);
  if (n === null || Number.isNaN(n)) return '-';
  if (currency === 'USD') {
    return `$${n.toLocaleString('en-US', { minimumFractionDigits: 2, maximumFractionDigits: 2 })}`;
  }
  return `${Math.round(n).toLocaleString('ko-KR')}원`;
};

const formatQty = (v) => {
  const n = toNum(v);
  if (n === null || Number.isNaN(n)) return '-';
  return n.toLocaleString('ko-KR', { maximumFractionDigits: 6 });
};

const formatRate = (v) => {
  const n = toNum(v);
  if (n === null || Number.isNaN(n)) return '-';
  const pct = n * 100;
  return `${pct > 0 ? '+' : ''}${pct.toFixed(2)}%`;
};

// 한국식 색상: 상승 빨강, 하락 파랑
const signClass = (v) => {
  const n = toNum(v);
  if (n === null || Number.isNaN(n) || n === 0) return '';
  return n > 0 ? 'pf-up' : 'pf-down';
};

const signed = (v, currency) => {
  const n = toNum(v);
  if (n === null || Number.isNaN(n)) return '-';
  return `${n > 0 ? '+' : ''}${formatMoney(v, currency)}`;
};

// Price 객체({ krw, usd }) 를 통화별 줄로 표시
const PriceLines = ({ price, withSign = false }) => {
  if (!price) return <span>-</span>;
  const fmt = withSign ? signed : formatMoney;
  const lines = [];
  if (price.krw !== null && price.krw !== undefined) {
    lines.push(<div key="krw" className={withSign ? signClass(price.krw) : ''}>{fmt(price.krw, 'KRW')}</div>);
  }
  if (price.usd !== null && price.usd !== undefined) {
    lines.push(<div key="usd" className={withSign ? signClass(price.usd) : ''}>{fmt(price.usd, 'USD')}</div>);
  }
  return lines.length ? <>{lines}</> : <span>-</span>;
};

/**
 * 보유종목 페이지 - 토스증권 Open API (읽기 전용)
 */
const Portfolio = () => {
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null); // { status, message }
  const [updatedAt, setUpdatedAt] = useState(null);

  const [tokenInput, setTokenInput] = useState('');

  const load = useCallback(async (tokenOverride) => {
    setLoading(true);
    setError(null);
    try {
      // 인터셉터가 에러를 메시지만 담은 Error 로 바꾸므로 설정 여부는 따로 확인한다
      const status = await getPortfolioStatus();
      if (!status?.configured) {
        setData(null);
        setError({ notConfigured: true });
        return;
      }
      // 접근 토큰은 탭을 닫으면 사라지도록 sessionStorage 에만 보관한다
      const token = tokenOverride ?? sessionStorage.getItem(TOKEN_KEY) ?? '';
      if (status.tokenRequired && !token) {
        setData(null);
        setError({ needToken: true });
        return;
      }
      const result = await getHoldings(undefined, token);
      if (token) sessionStorage.setItem(TOKEN_KEY, token);
      setData(result);
      setUpdatedAt(new Date());
    } catch (e) {
      setData(null);
      if (String(e.message).includes('접근 토큰')) {
        sessionStorage.removeItem(TOKEN_KEY);
        setError({ needToken: true, message: '접근 토큰이 올바르지 않습니다.' });
      } else {
        setError({ message: e.message || '알 수 없는 오류' });
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const submitToken = (e) => {
    e.preventDefault();
    if (tokenInput.trim()) load(tokenInput.trim());
  };

  const overview = data?.overview;
  const items = overview?.items ?? [];

  return (
    <div className="portfolio fade-in">
      <div className="pf-header">
        <div>
          <Link to="/" className="pf-back">← 홈</Link>
          <h1 className="pf-title">내 보유종목</h1>
          {data?.account && (
            <p className="pf-sub">
              토스증권 {data.account.accountNo}
              {updatedAt && ` · ${updatedAt.toLocaleTimeString('ko-KR')} 기준`}
            </p>
          )}
        </div>
        <button className="pf-refresh" onClick={() => load()} disabled={loading}>
          {loading ? '불러오는 중…' : '새로고침'}
        </button>
      </div>

      {loading && !data && <div className="pf-card pf-center">보유종목을 불러오는 중입니다…</div>}

      {error?.notConfigured && (
        <div className="pf-card">
          <h3>토스증권 연동이 아직 설정되지 않았습니다</h3>
          <ol className="pf-steps">
            <li>토스증권 앱의 설정 &gt; Open API 에서 client_id / client_secret 을 발급합니다.</li>
            <li>같은 화면에서 이 서버의 공인 IP 를 허용 IP 로 등록합니다.</li>
            <li>백엔드 <code>.env</code> 에 <code>TOSS_CLIENT_ID</code>, <code>TOSS_CLIENT_SECRET</code> 을 넣고 서버를 다시 시작합니다.</li>
          </ol>
        </div>
      )}

      {error?.needToken && (
        <form className={`pf-card ${error.message ? 'pf-error' : ''}`} onSubmit={submitToken}>
          <h3>접근 토큰이 필요합니다</h3>
          <p className="pf-hint">
            {error.message || '서버의 PORTFOLIO_ACCESS_TOKEN 값을 입력하세요. 이 탭을 닫으면 사라집니다.'}
          </p>
          <div className="pf-token-row">
            <input
              type="password"
              className="pf-token-input"
              value={tokenInput}
              onChange={(e) => setTokenInput(e.target.value)}
              placeholder="접근 토큰"
              autoComplete="off"
            />
            <button className="pf-refresh" type="submit" disabled={loading}>확인</button>
          </div>
        </form>
      )}

      {error && !error.notConfigured && !error.needToken && (
        <div className="pf-card pf-error">
          <h3>보유종목을 가져오지 못했습니다</h3>
          <p>{error.message}</p>
          <button className="pf-refresh" onClick={() => load()}>다시 시도</button>
        </div>
      )}

      {overview && (
        <>
          <div className="pf-summary">
            <div className="pf-card">
              <div className="pf-label">총 평가금액</div>
              <div className="pf-value"><PriceLines price={overview.marketValue?.amount} /></div>
              <div className="pf-meta">투자원금 <PriceLines price={overview.totalPurchaseAmount} /></div>
            </div>
            <div className="pf-card">
              <div className="pf-label">총 손익</div>
              <div className={`pf-value ${signClass(overview.profitLoss?.rate)}`}>
                <PriceLines price={overview.profitLoss?.amount} withSign />
              </div>
              <div className={`pf-meta ${signClass(overview.profitLoss?.rate)}`}>
                {formatRate(overview.profitLoss?.rate)}
              </div>
            </div>
            <div className="pf-card">
              <div className="pf-label">오늘 손익</div>
              <div className={`pf-value ${signClass(overview.dailyProfitLoss?.rate)}`}>
                <PriceLines price={overview.dailyProfitLoss?.amount} withSign />
              </div>
              <div className={`pf-meta ${signClass(overview.dailyProfitLoss?.rate)}`}>
                {formatRate(overview.dailyProfitLoss?.rate)}
              </div>
            </div>
          </div>
          <p className="pf-note">전체 손익률은 전체 자산을 현재 환율로 원화 환산한 기준입니다.</p>

          {items.length === 0 ? (
            <div className="pf-card pf-center">보유 중인 종목이 없습니다.</div>
          ) : (
            <div className="pf-card pf-table-wrap">
              <table className="pf-table">
                <thead>
                  <tr>
                    <th>종목</th>
                    <th>수량</th>
                    <th>평균 매수가</th>
                    <th>현재가</th>
                    <th>평가금액</th>
                    <th>손익</th>
                    <th>오늘</th>
                  </tr>
                </thead>
                <tbody>
                  {items.map((it) => (
                    <tr key={`${it.marketCountry}-${it.symbol}`}>
                      <td>
                        <div className="pf-name">
                          {it.marketCountry === 'US' ? (
                            <Link to={`/dashboard/${it.symbol}`}>{it.name}</Link>
                          ) : (
                            it.name
                          )}
                        </div>
                        <div className="pf-symbol">{it.symbol} · {it.marketCountry}</div>
                      </td>
                      <td>{formatQty(it.quantity)}</td>
                      <td>{formatMoney(it.averagePurchasePrice, it.currency)}</td>
                      <td>{formatMoney(it.lastPrice, it.currency)}</td>
                      <td>{formatMoney(it.marketValue?.amount, it.currency)}</td>
                      <td className={signClass(it.profitLoss?.amount)}>
                        <div>{signed(it.profitLoss?.amount, it.currency)}</div>
                        <div className="pf-symbol">{formatRate(it.profitLoss?.rate)}</div>
                      </td>
                      <td className={signClass(it.dailyProfitLoss?.amount)}>
                        <div>{signed(it.dailyProfitLoss?.amount, it.currency)}</div>
                        <div className="pf-symbol">{formatRate(it.dailyProfitLoss?.rate)}</div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </>
      )}
    </div>
  );
};

export default Portfolio;
