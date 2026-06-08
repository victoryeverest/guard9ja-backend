# GuardianShield - Security Audit & Hardening Report

## Issues Found & Fixed

### 🔴 CRITICAL (Life-Threatening if Exploited)

| # | Issue | Module | Risk | Fix |
|---|-------|--------|------|-----|
| 1 | **Anyone could cancel any SOS alert** | SOS | Attacker could silence a real emergency | Only alert OWNER can cancel; audit-logged |
| 2 | **Anyone could resolve any SOS alert** | SOS | Attacker could mark active SOS as resolved | Only owner, responder, or security agents can resolve |
| 3 | **No duplicate SOS prevention** | SOS | Spam SOS alerts could overwhelm the system | Only 1 active SOS per user at a time |
| 4 | **Negotiation logs visible to anyone** | Missing | Kidnapper phone numbers, ransom amounts exposed | Only case reporter + authorities can view |
| 5 | **Anyone could send community alerts** | Community | False alerts could cause panic or desensitize | Only community members can send alerts |
| 6 | **Anyone could create travel advisories** | Routes | Fake advisories could lure people into danger | Only verified users or security agents |
| 7 | **Exact GPS coordinates exposed publicly** | SOS/Incidents | Enables precise location tracking of victims | Coordinates rounded to ~1km for public views |

### 🟠 HIGH (Privacy & Abuse Risks)

| # | Issue | Module | Risk | Fix |
|---|-------|--------|------|-----|
| 8 | **No rate limiting on any endpoint** | All | Spam, brute force, DoS attacks | Rate limiting on all sensitive endpoints |
| 9 | **Device tokens in API responses** | Accounts | Push notification token exposure | Removed from all serializers; dedicated update endpoint only |
| 10 | **Exact coordinates in user profile** | Accounts | Location tracking of users | Removed from all serializers |
| 11 | **No coordinate validation** | All | Arbitrary coordinates could be injected | All coordinates validated against Nigeria bounds |
| 12 | **Single dispute could mark incident as disputed** | Incidents | One person could suppress legitimate reports | Requires 3+ disputes from different users |
| 13 | **No SOS location stream rate limit** | SOS | Could flood server with location updates | 12 updates/minute max |
| 14 | **Corroboration could be submitted multiple times** | Incidents | One user could artificially verify a report | One corroboration per user per incident |
| 15 | **Convoy organizer could leave** | Routes | Convoy becomes leaderless | Organizers must transfer ownership or cancel |
| 16 | **'immediate' priority alerts from anyone** | Community | Could cause mass panic | Requires admin/security_agent role |
| 17 | **No minimum description length** | Incidents | Low-effort spam reports | Minimum 20 characters required |
| 18 | **No input sanitization** | All | XSS, injection attacks | All free-text inputs sanitized |
| 19 | **Suspended community members could rejoin** | Community | Banned users return | Blocked with error message |

### 🟡 MEDIUM (Configuration & Hardening)

| # | Issue | Module | Risk | Fix |
|---|-------|--------|------|-----|
| 20 | **DEBUG=True in production** | Settings | Error details exposed to attackers | Auto-disabled when DJANGO_DEBUG=False |
| 21 | **ALLOWED_HOSTS='*' in production** | Settings | Host header injection | Only '*' in development; must set in production |
| 22 | **No SSL enforcement** | Settings | Man-in-the-middle attacks | SECURE_SSL_REDIRECT, HSTS in production |
| 23 | **CORS allows all origins** | Settings | Cross-origin attacks | Only enabled in DEBUG mode |
| 24 | **JWT tokens too long-lived** | Auth | Stolen tokens valid for too long | Access: 1hr (was 2hr), Refresh: 3 days (was 7) |
| 25 | **No global API throttling** | DRF | API abuse | 30/hr anonymous, 200/hr authenticated |
| 26 | **API docs enabled in production** | Settings | Exposes API structure | Disabled when DEBUG=False |
| 27 | **No security audit logging** | All | No forensic trail for abuse | Full audit logging for all security events |
| 28 | **Username could impersonate authorities** | Auth | Fake "police" or "admin" accounts | Forbidden words in username validation |
| 29 | **Phone numbers in negotiation analysis not masked** | Missing | Kidnapper phone numbers exposed | Masked unless user is authority |
| 30 | **No file upload validation** | All | Malicious file uploads | Type and size validation on all uploads |
| 31 | **No limit on emergency contacts** | Accounts | Could store excessive data | Max 5 contacts |
| 32 | **Community last admin could leave** | Community/Support | Group becomes unmanaged | Last admin must transfer before leaving |
| 33 | **No rate limiting on password change** | Auth | Brute force password attacks | 3 attempts per hour |

## Security Infrastructure Added

### 1. `config/security.py` - Centralized Security Utilities
- **Rate limiting decorator** with cache-backed counting
- **Coordinate validation** against Nigeria bounds
- **Phone number validation** for Nigerian format
- **Text sanitization** (XSS, injection, null bytes, HTML stripping)
- **File upload validation** (type, size, extension matching)
- **Data masking** for phone numbers and emails
- **Audit logger** with structured security event logging
- **Permission helpers** for community membership checks

### 2. `config/permissions.py` - Granular Access Control
- `IsOwnerOrReadOnly` - Only object owners can modify
- `IsCommunityMember` / `IsCommunityAdmin` - Community-based access
- `IsVerifiedOrReadOnly` - Verified users for sensitive operations
- `IsSecurityAgentOrAdmin` - Authority-level access
- `IsSOSOwnerOrResponder` - SOS-specific ownership
- `CanSendAlert` - Community alert authorization
- `CanCreateAdvisory` - Travel advisory authorization
- `CanCreateSafetyZone` - Safety zone creation authorization
- `IsNegotiationOwner` - Negotiation log access control

### 3. `config/settings.py` - Production Hardening
- SSL redirect, HSTS, secure cookies in production
- DRF throttling (30/hr anon, 200/hr user)
- JWT token lifetime reduction
- CORS restrictions
- Security logging to file
- File upload size limits
- Session security settings

## Rate Limits Summary

| Endpoint | Limit | Window |
|----------|-------|--------|
| SOS Trigger | 5/hour | Per user |
| SOS Cancel | 5/hour | Per user |
| SOS Location Stream | 12/minute | Per user |
| SOS Acknowledge | 20/minute | Per user |
| Incident Report | 10/hour | Per user |
| Corroboration | 20/hour | Per user |
| Missing Person Register | 20/day | Per user |
| Sighting Report | 15/hour | Per user |
| Negotiation Log | 30/hour | Per user |
| Community Create | 3/day | Per user |
| Community Join | 5/hour | Per user |
| Community Alert | 10/hour | Per user |
| Convoy Create | 5/hour | Per user |
| Convoy Join | 10/hour | Per user |
| Advisory Create | 10/hour | Per user |
| Evidence Upload | 20/hour | Per user |
| Registration | 5/hour | Per IP |
| Password Change | 3/hour | Per user |
| Location Update | 30/minute | Per user |
