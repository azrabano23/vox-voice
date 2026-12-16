// Team additions: known-answer tests for the Robot and Echo live effects.
#include "voice_transform.h"
#include <cassert>
#include <cmath>
#include <cstdio>
#include <vector>
static VoiceTransform v;
static std::vector<int16_t> run(unsigned kind,const std::vector<int16_t>&x){v.reset(kind);std::vector<int16_t> y;for(auto s:x)y.push_back(v.tick(s));return y;}
static double bin(const std::vector<int16_t>&y,double f,unsigned from){double re=0,im=0;for(unsigned n=from;n<y.size();n++){re+=y[n]*cos(2*M_PI*f*n/16000);im+=y[n]*sin(2*M_PI*f*n/16000);}return hypot(re,im)/(y.size()-from);}
int main(){
 // Sine table: full-period symmetry and peak.
 for(uint32_t i=0;i<256;i++){int32_t a=VoiceTransform::sineQ15(i<<24);double e=32767*sin(2*M_PI*i/256);assert(fabs(a-e)<=1.0);}
 // Robot: a 1 kHz tone ring-modulated by 50 Hz -> sidebands at 950 and 1050 Hz, carrier tone gone.
 std::vector<int16_t> tone(16000);for(unsigned n=0;n<tone.size();n++)tone[n]=int16_t(16000*sin(2*M_PI*1000*n/16000));
 auto r=run(VoiceTransform::ROBOT,tone);
 double lo=bin(r,950,0),hi=bin(r,1050,0),mid=bin(r,1000,0);
 printf("robot: 950Hz=%.0f 1050Hz=%.0f 1000Hz=%.0f\n",lo,hi,mid);
 assert(lo>3500 && hi>3500 && mid<100);
 // Echo: impulse returns at D, 2D, 3D with gain 0.4, 0.16, 0.064.
 std::vector<int16_t> imp(6000,0);imp[0]=20000;
 auto e=run(VoiceTransform::ECHO,imp);
 const unsigned D=VoiceTransform::ECHO_DELAY;
 printf("echo: y[0]=%d y[D]=%d y[2D]=%d y[3D]=%d\n",e[0],e[D],e[2*D],e[3*D]);
 assert(e[0]==20000 && abs(e[D]-8000)<=1 && abs(e[2*D]-3200)<=2 && abs(e[3*D]-1280)<=3);
 for(unsigned n=1;n<6000;n++)if(n%D)assert(e[n]==0);
 // Saturation: full-scale DC never wraps, stays within the +/-32700 clamp.
 std::vector<int16_t> loud(8000,32767);
 for(auto s:run(VoiceTransform::ECHO,loud))assert(s<=32700 && s>=-32700);
 for(auto s:run(VoiceTransform::ROBOT,loud))assert(s<=32700 && s>=-32700);
 // Switching effects resets state: echo history is cleared.
 v.reset(VoiceTransform::ECHO);for(int i=0;i<3000;i++)v.tick(10000);v.reset(VoiceTransform::ECHO);
 for(unsigned n=0;n<4000;n++)assert(v.tick(0)==0);
 // Delays: tremolo keeps 60 ms, every other effect 32 ms.
 for(unsigned k=0;k<VoiceTransform::COUNT;k++)assert(VoiceTransform::extraDelayBlocks(k)==(k==2?15u:8u));
 puts("team effects: all checks passed");
}
