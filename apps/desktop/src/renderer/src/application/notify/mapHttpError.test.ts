import { t } from '../../i18n.ts'
import assert from 'node:assert/strict'
import { describe, it } from 'node:test'
import { mapHttpError } from './mapHttpError.ts'
describe('mapHttpError', () => {
  it('maps network failure', () => {
    const mapped = mapHttpError(
      {
        message: 'Network Error',
      },
      t('dcdc2db74dcf4fb1'),
    )
    assert.equal(mapped.title, t('7061b82ecce57f19'))
    assert.match(mapped.description ?? '', /无法连接后端/)
  })
  it('maps timeout', () => {
    const mapped = mapHttpError({
      code: 'ECONNABORTED',
      message: 'timeout',
    })
    assert.match(mapped.description ?? '', /超时/)
  })
  it('maps 404', () => {
    const mapped = mapHttpError({
      response: {
        status: 404,
        data: {},
      },
    })
    assert.match(mapped.description ?? '', /不存在/)
  })
  it('maps 5xx', () => {
    const mapped = mapHttpError({
      response: {
        status: 502,
        data: {},
      },
    })
    assert.match(mapped.description ?? '', /服务异常/)
  })
  it('maps fastapi detail string and array', () => {
    assert.equal(
      mapHttpError({
        response: {
          status: 400,
          data: {
            detail: t('291ab53cf313ca3e'),
          },
        },
      }).description,
      t('291ab53cf313ca3e'),
    )
    assert.equal(
      mapHttpError({
        response: {
          status: 422,
          data: {
            detail: [
              {
                msg: t('72e1a86b4b2ffd02'),
              },
            ],
          },
        },
      }).description,
      t('72e1a86b4b2ffd02'),
    )
  })
})
