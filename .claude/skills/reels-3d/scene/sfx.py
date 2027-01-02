import numpy as np,subprocess,wave
SR=48000;N=int(59.8*SR);r=np.random.default_rng(1)
v=np.frombuffer(subprocess.run(['ffmpeg','-v','error','-i','voice.mp3','-ac','1','-ar',str(SR),'-f','f32le','-'],capture_output=True).stdout,'f4')
m=np.zeros(N)
def bp(n,f0,f1):
    x=r.normal(size=n);y=np.zeros(n);X=np.fft.rfft(x);F=np.fft.rfftfreq(n,1/SR)
    a=np.fft.irfft(X*np.exp(-(np.log((F+1)/f0)/.55)**2),n);b=np.fft.irfft(X*np.exp(-(np.log((F+1)/f1)/.55)**2),n)
    a/=a.std();b/=b.std();w=np.linspace(0,1,n);return a*(1-w)+b*w
def add(t,y,g):
    i=max(0,int(t*SR));y=y[:N-i];m[i:i+len(y)]+=y*g
def whoosh(t,d=.5,g=.02,up=True):
    n=int(d*SR);w=np.linspace(0,1,n);add(t,bp(n,*((500,1900) if up else (1900,450)))*np.sin(np.pi*w**.7)**2,g)
def pop(t,f=420,g=.07):
    n=int(.14*SR);x=np.arange(n)/SR;add(t,np.sin(2*np.pi*(f*x+f*.5*(1-np.exp(-x*40))/40))*np.exp(-x*32)*np.minimum(1,x*900),g)
def thud(t,g=.13):
    n=int(.35*SR);x=np.arange(n)/SR;add(t,np.sin(2*np.pi*(62*x+70*(1-np.exp(-x*30))/30))*np.exp(-x*11)*np.minimum(1,x*500),g)
def click(t,g=.05):
    n=int(.03*SR);x=np.arange(n)/SR;add(t,(bp(n,2600,3200)*.5+np.sin(2*np.pi*1500*x))*np.exp(-x*220),g)
def chime(t,g=.03):
    n=int(1.1*SR);x=np.arange(n)/SR
    for k,f in enumerate([784,1175,1568]): add(t+k*.06,np.sin(2*np.pi*f*x)*np.exp(-x*5)*np.minimum(1,x*300),g/(k+1))
whoosh(0,.55)
for i in range(4):pop(2.42+i*.16,360+i*50)
whoosh(4.5,.8,.02,False);whoosh(5.4,.7);thud(5.85,.1)
pop(7.1);[click(9.25+i*.12,.02) for i in range(6)];[click(10.75+i*.085,.022) for i in range(19)]
for t in(12.68,13.58,14.78):whoosh(t-.05,.35,.016);pop(t+.18,330,.05)
whoosh(16,1.9,.016);whoosh(19.0,.6);thud(19.5,.14)
whoosh(21.8,.5,.016);whoosh(22.35,.7,.016);pop(23.2,520)
pop(24.02);pop(24.45,520);[click(24.85+i*.095+.02*r.random(),.016) for i in range(20)]
for i in range(3):pop(27.42+i*.14,380+i*60,.05)
pop(28.45,300);click(29.15,.09);chime(29.2)
for t in(30.08,31.04,32.16):whoosh(t-.05,.35,.016);pop(t+.2,330,.05)
whoosh(33.85,.6);whoosh(35.9,.7,.02,False);thud(36.5,.14);whoosh(38.8,.6,.012,False)
whoosh(40.1,1);chime(41,.03)
for t in(44.15,46.8,48.4):whoosh(t-.05,.4,.016);pop(t+.25,340,.055)
whoosh(50.78,.7);pop(51.1);whoosh(52.75,.7);whoosh(55.25,.6,.014)
for i in range(4):pop(56.08+i*.07,330+i*70,.07)
thud(56.3,.12);chime(56.45,.03)
print('sfx peak',abs(m).max(),'voice rms',v.std())
o=m.copy();o[:len(v)]+=v;o*=10**(3.5/20);print('peak',abs(o).max());o=np.clip(o,-.97,.97)
w=wave.open('mix.wav','wb');w.setnchannels(1);w.setsampwidth(2);w.setframerate(SR);w.writeframes((o*32767).astype('<i2').tobytes())
