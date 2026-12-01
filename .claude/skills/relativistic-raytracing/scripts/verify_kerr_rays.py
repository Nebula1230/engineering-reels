"""Single-ray port of the v2 shader integrator, to debug it against known results.
Checks: (1) far camera, ray aimed 10 deg off the hole must escape almost undeflected;
(2) a=0: critical impact parameter b = 3*sqrt(3) ~ 5.196 separates capture from escape."""
import math

def trace(rc, thc, nr, nth, nph, a, ds_scale=1.0, steps=20000):
    a2 = a * a; rh = 1 + math.sqrt(1 - a2)
    r, th, ph = rc, thc, 0.0
    s, c = math.sin(th), math.cos(th)
    S = r*r + a2*c*c; D = r*r - 2*r + a2
    A = (r*r + a2)**2 - a2*D*s*s; om = 2*a*r/A
    Eloc = 1/(math.sqrt(S*D/A) + om*math.sqrt(A/S)*s*nph)
    L = Eloc*nph*math.sqrt(A/S)*s
    pr = Eloc*nr*math.sqrt(S/D); pth = Eloc*nth*math.sqrt(S)
    Q = pth*pth + c*c*(L*L/(s*s) - a2)
    rd, thd = D*pr, pth
    for i in range(steps):
        sn = max(abs(math.sin(th)), 1e-4)
        ds = (0.05 + 0.08*r*min(max((r - rh)/3, 0.15), 1.0)) * ds_scale
        SS = r*r + a2*math.cos(th)**2; h = ds/SS
        P = r*r + a2 - a*L
        Rp = 4*r*P - (2*r - 2)*((L - a)**2 + Q)
        Tp = -2*a2*math.cos(th)*sn + 2*L*L*math.cos(th)/sn**3
        rm, thm = r + 0.5*h*rd, th + 0.5*h*thd
        rdm, thdm = rd + 0.25*h*Rp, thd + 0.25*h*Tp
        snm = max(abs(math.sin(thm)), 1e-4)
        Pm = rm*rm + a2 - a*L; Dm = rm*rm - 2*rm + a2
        Rpm = 4*rm*Pm - (2*rm - 2)*((L - a)**2 + Q)
        Tpm = -2*a2*math.cos(thm)*snm + 2*L*L*math.cos(thm)/snm**3
        phdm = a*Pm/Dm - a + L/snm**2
        r += h*rdm; th += h*thdm; ph += h*phdm
        rd += 0.5*h*Rpm; thd += 0.5*h*Tpm
        # stay on the exact constraint surface: (dr/dtau)^2 = R(r), (dtheta/dtau)^2 = Theta(theta)
        Rn = (r*r + a2 - a*L)**2 - (r*r - 2*r + a2)*((L - a)**2 + Q)
        if Rn > 0: rd = math.copysign(math.sqrt(Rn), rd)
        sn2 = max(math.sin(th)**2, 1e-8)
        Tn = Q + a2*math.cos(th)**2 - L*L*math.cos(th)**2/sn2
        if Tn > 0: thd = math.copysign(math.sqrt(Tn), thd)
        if r < rh*1.01: return 'captured', i
        if r > 400 and rd > 0: return 'escaped', i
    return 'ran out', steps

# (1) far camera, 10 degrees off the hole direction
ang = math.radians(10)
print('far, 10deg off:', trace(65, math.radians(84), -math.cos(ang), 0.0, math.sin(ang), 0.9))
print('far, 2deg off :', trace(65, math.radians(84), -math.cos(math.radians(2)), 0.0, math.sin(math.radians(2)), 0.9))
# (2) Schwarzschild critical impact parameter from r0 = 1000 (sin(alpha) ~ b/r0)
for b in (5.0, 5.15, 5.25, 5.5):
    al = math.asin(b/1000*math.sqrt(1 - 2/1000))
    print(f'a=0 b={b}:', trace(1000, math.pi/2, -math.cos(al), 0.0, math.sin(al), 0.0))
