#!/usr/bin/env python3
"""Dual LCD clock: generic strobed parallel stream when negotiated, existing batch/I2C otherwise."""
import pathlib,sys
sys.path.insert(0,str(pathlib.Path(__file__).resolve().parents[1]))
from examples.batch_lcd_clock import BatchClockLCD,main
from examples.semantic_benchmark import lcd_strobe_batches

class SemanticClockLCD(BatchClockLCD):
    def put(self,row,col,chars):
        if not self.io.supports_strobe():return super().put(row,col,chars)
        for steps in lcd_strobe_batches(row,col,chars):self.io.strobe_sequence(steps)
        self.last_data=None
        self.rs_state=0

if __name__=='__main__':main(batch=True,lcd_class=SemanticClockLCD)
