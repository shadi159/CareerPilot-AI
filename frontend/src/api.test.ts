import {describe,it,expect,vi,afterEach} from 'vitest';
import {safeLink,jobQuery,api,ApiError} from './api';
afterEach(()=>vi.unstubAllGlobals());
describe('API and safe rendering helpers',()=>{
  it('rejects unsafe URL schemes and credentials',()=>{
    expect(safeLink('javascript:alert(1)')).toBeUndefined();
    expect(safeLink('https://user:password@example.com')).toBeUndefined();
    expect(safeLink('https://example.com/job')).toBe('https://example.com/job');
  });
  it('encodes region and search filters',()=>{
    const query=new URLSearchParams(jobQuery('חיפה & north',true,'hybrid','14'));
    expect(query.get('location')).toBe('חיפה & north');
    expect(query.get('region')).toBe('north_israel');
    expect(query.get('max_age_days')).toBe('14');
  });
  it('attaches access token only to local API and does not cache',async()=>{
    const fetch=vi.fn().mockResolvedValue(new Response(JSON.stringify({ok:true}),{status:200}));
    vi.stubGlobal('fetch',fetch);
    await expect(api('/api/v1/auth/me','test-token')).resolves.toEqual({ok:true});
    const [,opts]=fetch.mock.calls[0];
    expect(opts.headers.get('Authorization')).toBe('Bearer test-token');
    expect(opts.cache).toBe('no-store');
    await expect(api('https://example.com','test-token')).rejects.toThrow();
    expect(fetch).toHaveBeenCalledTimes(1);
  });
  it('reports expired access',async()=>{
    vi.stubGlobal('fetch',vi.fn().mockResolvedValue(new Response('{"detail":"expired"}',{status:401})));
    await expect(api('/api/v1/auth/me')).rejects.toBeInstanceOf(ApiError);
  });
});
