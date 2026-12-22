#!/usr/bin/env python3
"""Dual LCD clock using compact v0.9 peripheral transactions.

Falls back to the original v0.8 host GPIO and staged I2C operations.
Hardware demonstration requires two verified nodes and the documented wiring.
"""
import pathlib
import sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))

from nlp_io import Op
from nlp_batch import compact
from examples.dual_lcd_clock import ClockLCD, main


def lcd_byte(value, data=(7,6,5,3), enable=11):
    """Generic port-write plus bounded pulse, preserving nibble and 50 us delay."""
    steps=[]
    for nibble in (value>>4,value&15):
        bits=sum(((nibble>>i)&1)<<pin for i,pin in enumerate(data))
        steps.extend(((Op.PORT,0,0xE8,bits),(33,enable,0,2)))
    steps.append((32,0,0,50))
    return steps


def lcd_batches(row,col,chars):
    """LCD address + initial character fit exactly in 32 compact bytes.
    Subsequent two-character bursts use the advancing LCD cursor."""
    if not chars:
        return []
    out=[]
    first=lcd_byte(0x80+row*0x40+col)+[(Op.WRITE,12,0,1)]+lcd_byte(ord(chars[0]))+[(Op.WRITE,12,0,0)]
    compact(first)  # validate fit before serial side effects
    out.append(first)
    for i in range(1,len(chars),2):
        steps=[(Op.WRITE,12,0,1)]
        for char in chars[i:i+2]:
            steps+=lcd_byte(ord(char))
        steps.append((Op.WRITE,12,0,0))
        compact(steps);out.append(steps)
    return out


class BatchClockLCD(ClockLCD):
    def put(self,row,col,chars):
        if not self.io.supports_batch():
            return super().put(row,col,chars)
        # Initialization and every prior successful burst leave RS=E=0.
        # If any transaction outcome is unknown, the application stops instead of retrying.
        for steps in lcd_batches(row,col,chars):
            self.io.sequence(steps)
        self.last_data=None  # old GPIO state cache is invalid after local execution
        self.rs_state=0


if __name__ == "__main__":
    main(batch=True,lcd_class=BatchClockLCD)
