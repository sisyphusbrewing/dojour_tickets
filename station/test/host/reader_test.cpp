#include "reader.h"
#include <cassert>
HardwareSerial Serial1; extern uint8_t mem[135][4]; extern int fake_drop_every, fake_drops; extern uint8_t fake_id; extern bool fake_gone; extern int fake_rests; extern bool fake_rest_brings_back;
// Keep asking until the station has an answer about the card (it lets a card
// land before its first read, and reads again by itself after a failed read).
static bool poll(Tag &t){ for(int i=0;i<200;i++) if(reader_poll(t)) return true; return false; }
int main(){
  // blank NTAG215 as shipped
  uint8_t cc[4]={0xE1,0x10,0x3E,0x00}; memcpy(mem[3],cc,4); mem[4][0]=0x03; mem[4][1]=0; mem[4][2]=0xFE;
  Tag t; assert(poll(t)); assert(t.kind==TAG_BLANK);
  String err; const char*code="0123456789abcdef0123456789abcdef";
  assert(reader_write(code,err));
  assert(mem[3][3]==0x0F && mem[2][2]==0xFF && mem[2][3]==0xFF && mem[0x82][0]==0xFF);
  // print the NDEF bytes
  for(int p=4;p<4+20;p++) for(int i=0;i<4;i++) printf("%02X ",mem[p][i]); printf("\n");
  for(int k=0;k<5;k++) millis();
  for(int k=0;k<10;k++) millis();
  Tag u; assert(poll(u)); printf("kind=%d code=%s\n",u.kind,u.code); assert(u.kind==TAG_OURS && !strcmp(u.code,code));
  assert(reader_write(code,err)); assert(!reader_write("ffffffffffffffffffffffffffffffff",err)); printf("other code on locked: %s\n",err.c_str());
  // a card with someone else's link
  memset(mem,0,sizeof mem); memcpy(mem[3],cc,4);
  const uint8_t other[]={0x03,0x0F,0xD1,0x01,0x0B,0x55,0x04,'e','x','a','m','p','l','e','.','c','o','m',0xFE,0,0};
  memcpy(mem[4],other,sizeof other); for(int k=0;k<10;k++) millis();
  Tag o; assert(poll(o)); assert(o.kind==TAG_OTHER);
  printf("why: %s\n", reader_card_note().c_str());
  assert(reader_card_note().find("isn't our link") != std::string::npos);

  // A weak signal: every 3rd read or write fails and the card lets go. The station
  // finds the card again each time and carries on, so a blank is still read
  // as a blank, written, read back and locked.
  memset(mem,0,sizeof mem); memcpy(mem[3],cc,4); mem[4][0]=0x03; mem[4][2]=0xFE;
  fake_drop_every=3; fake_drops=0; for(int k=0;k<10;k++) millis();
  Tag w; assert(poll(w)); assert(w.kind==TAG_BLANK); assert(fake_drops>=2);
  assert(reader_write(code,err)); assert(mem[3][3]==0x0F && mem[2][2]==0xFF);
  for(int k=0;k<10;k++) millis();
  Tag w2; assert(poll(w2)); assert(w2.kind==TAG_OURS && !strcmp(w2.code,code));
  printf("weak signal: let go %d times, still read and written\n", fake_drops);

  // A different card slid into its place half way through: stop, don't carry on with the wrong card.
  // (Seen as a new card it is turned away, with the reason kept.)
  fake_drop_every=5; fake_id=2; for(int k=0;k<10;k++) millis();
  Tag x; assert(poll(x));        // card 2 is the one being read now
  fake_drop_every=0; fake_id=3;         // card 3 takes its place
  fake_drop_every=1;                    // and the very next page fails
  assert(!reader_write(code,err));
  fake_drop_every=0; fake_id=1;

  // A card that can't be read at all: the station reads it again by itself
  // (five tries, about a second apart) and only then says so, with the
  // reader's reason.
  fake_drop_every=1; for(int k=0;k<10;k++) millis();
  Tag n; int polls=0; while(!reader_poll(n)) { assert(reader_trying()); assert(++polls<200); }
  assert(n.kind==TAG_UNREAD); assert(reader_tries()==5); assert(!reader_trying()); assert(polls>=4);
  printf("why: %s\n", reader_card_note().c_str());
  assert(reader_card_note().find("couldn't read it (reader code 01)") != std::string::npos);
  assert(reader_card_note().find("chip 0044/00, 7-byte id") == 0);
  assert(reader_card_note().find("try 5") != std::string::npos);
  fake_drop_every=0;

  // A read that fails twice and then goes through: nobody has to lift the card.
  memset(mem,0,sizeof mem); memcpy(mem[3],cc,4); mem[4][0]=0x03; mem[4][2]=0xFE;
  for(int k=0;k<10;k++) millis();
  fake_drop_every=1; Tag r; assert(!reader_poll(r)); assert(reader_trying()); assert(reader_tries()==0);   // landing: not read yet
  polls=0; while(reader_tries()<2) { assert(!reader_poll(r)); assert(++polls<200); }
  fake_drop_every=0;
  polls=0; while(!reader_poll(r)) assert(++polls<200);
  assert(r.kind==TAG_BLANK); assert(reader_tries()==3);
  printf("read on try %d: %s\n", reader_tries(), reader_card_note().c_str());

  // Lifted away while the station was still trying: it says it couldn't read it, and stops trying.
  for(int k=0;k<10;k++) millis();
  fake_drop_every=1; Tag g; assert(!reader_poll(g)); assert(reader_tries()==0); polls=0; while(reader_tries()<1) { assert(!reader_poll(g)); assert(++polls<200); }
  assert(reader_trying());
  fake_gone=true; polls=0; while(!reader_poll(g)) assert(++polls<200);
  assert(g.kind==TAG_UNREAD); assert(!reader_trying());
  fake_gone=false; fake_drop_every=0;

  // A read fails and the card then can't be found at all, the way it happens
  // on the real reader: the station rests the radio, the card answers again,
  // and it is read without anyone lifting it.
  memset(mem,0,sizeof mem); memcpy(mem[3],cc,4); mem[4][0]=0x03; mem[4][2]=0xFE;
  for(int k=0;k<10;k++) millis();
  fake_drop_every=1; Tag q; assert(!reader_poll(q)); polls=0; while(reader_tries()<1) { assert(!reader_poll(q)); assert(++polls<200); }
  fake_drop_every=0; fake_gone=true; fake_rests=0; fake_rest_brings_back=true;
  polls=0; while(!reader_poll(q)) assert(++polls<200);
  assert(fake_rests==1); assert(q.kind==TAG_BLANK); assert(reader_tries()==2);
  printf("after a rest: %s\n", reader_card_note().c_str());
  assert(reader_card_note().find("found again after resting the radio") != std::string::npos);
  fake_rest_brings_back=false;

  // A card that only passes over the reader (sensed, gone before its first read) is nothing to report.
  for(int k=0;k<10;k++) millis();
  Tag pass; assert(!reader_poll(pass)); assert(reader_trying()); assert(reader_tries()==0);
  fake_gone=true; for(int k=0;k<40;k++) assert(!reader_poll(pass));
  assert(!reader_trying());
  fake_gone=false;
  puts("all good");
}
