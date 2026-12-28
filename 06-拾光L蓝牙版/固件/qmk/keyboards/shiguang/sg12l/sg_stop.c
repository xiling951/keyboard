// SPDX-License-Identifier: GPL-2.0-or-later
#include QMK_KEYBOARD_H
#include <hal.h>
#include "sg_priv.h"

// STM32F072 only. RM0091: EXTI18 is a direct USB wakeup source. The USB
// driver owns FSUSP and its wake interrupt. Stop solely when both the driver
// and the bus are suspended. IRQs become pending during WFI and are serviced
// after the 48 MHz clock has been restored. No keyboard-initiated wake.
__attribute__((noinline)) void sg_stop_usb(void){
#ifndef SG_NO_STOP
    chSysLock();
    if((USB->CNTR&USB_CNTR_FSUSP) && !(USB->ISTR&(USB_ISTR_WKUP|USB_ISTR_RESET))){
        RCC->APB1ENR|=RCC_APB1ENR_PWREN;
        (void)RCC->APB1ENR;
        uint32_t saved_scr=SCB->SCR,saved_imr=EXTI->IMR,saved_pwr=PWR->CR;
        EXTI->IMR |= EXTI_IMR_MR18;
        PWR->CR=(saved_pwr & ~PWR_CR_PDDS)|PWR_CR_LPDS;
        USB->CNTR|=USB_CNTR_LPMODE;
        SCB->SCR |= SCB_SCR_SLEEPDEEP_Msk;
        __DSB();
        __WFI();
        __ISB();
        SCB->SCR=saved_scr;
        RCC->CR2|=RCC_CR2_HSI48ON;
        uint32_t timeout=100000;
        while(!(RCC->CR2&RCC_CR2_HSI48RDY))if(!--timeout)NVIC_SystemReset();
        RCC->CFGR=(RCC->CFGR&~RCC_CFGR_SW)|RCC_CFGR_SW_HSI48;
        timeout=100000;
        while((RCC->CFGR&RCC_CFGR_SWS)!=RCC_CFGR_SWS_HSI48)if(!--timeout)NVIC_SystemReset();
        CRS->CR|=CRS_CR_AUTOTRIMEN|CRS_CR_CEN;
        USB->CNTR&=~USB_CNTR_LPMODE;
        EXTI->IMR=saved_imr;
        PWR->CR=saved_pwr;
    }
    chSysUnlock();
#endif
}
