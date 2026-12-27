#include "bsp_can_test.h"
#include "board_pins.h"

#define ALERT_ID     (0x321UL << CAN_TI0R_STID_Pos)
#define ALERT_MASK   (CAN_RI0R_STID | CAN_RI0R_IDE | CAN_RI0R_RTR)

/* Bound every poll even when the tick source or peripheral is absent. */
static uint8_t WaitForBits(volatile uint32_t *reg, uint32_t mask, uint32_t value)
{
    uint32_t left = 8192U;
    while (left-- != 0U) {
        if ((*reg & mask) == value) { return 1U; }
    }
    return 0U;
}

static uint8_t SendFrame(uint32_t payload, uint8_t internal)
{
    CAN_TxMailBox_TypeDef *tx = &CAN1->sTxMailBox[0];
    CAN_FIFOMailBox_TypeDef *rx = &CAN1->sFIFOMailBox[0];
    uint8_t ok = 0U;

    /* On this part USB and CAN share packet memory. Never take over either. */
    if (RCC->APB1ENR & (RCC_APB1ENR_USBEN | RCC_APB1ENR_CAN1EN)) { return 0U; }
    RCC->APB1ENR |= RCC_APB1ENR_CAN1EN;
    (void)RCC->APB1ENR;
    CAN1->MCR = CAN_MCR_INRQ | CAN_MCR_NART;
    if (!WaitForBits(&CAN1->MSR, CAN_MSR_INAK | CAN_MSR_SLAK, CAN_MSR_INAK)) { goto done; }

    /* Virtual bus or silent loopback, no GPIO/AFIO changes. At 36 MHz: 4 x (1+13+4). */
    CAN1->BTR = (internal ? (CAN_BTR_SILM | CAN_BTR_LBKM) : 0U) | (12UL << CAN_BTR_TS1_Pos) |
                (3UL << CAN_BTR_TS2_Pos) | 3UL;
    CAN1->FMR |= CAN_FMR_FINIT;
    CAN1->FA1R = 0U;
    CAN1->FM1R = 0U;
    CAN1->FS1R = CAN_FS1R_FSC0;
    CAN1->FFA1R = 0U;
    CAN1->sFilterRegister[0].FR1 = ALERT_ID;
    CAN1->sFilterRegister[0].FR2 = ALERT_MASK;
    CAN1->FA1R = CAN_FA1R_FACT0;
    CAN1->FMR &= ~CAN_FMR_FINIT;
    CAN1->MCR = CAN_MCR_NART;
    if (!WaitForBits(&CAN1->MSR, CAN_MSR_INAK | CAN_MSR_SLAK, 0U)) { goto done; }
    if (!(CAN1->TSR & CAN_TSR_TME0) || (CAN1->RF0R & CAN_RF0R_FMP0)) { goto done; }

    CAN1->TSR = CAN_TSR_RQCP0;
    tx->TDTR = 4U;
    tx->TDLR = payload;
    tx->TIR = ALERT_ID | CAN_TI0R_TXRQ;
    if (!WaitForBits(&CAN1->TSR, CAN_TSR_RQCP0, CAN_TSR_RQCP0) ||
        !(CAN1->TSR & CAN_TSR_TXOK0)) { goto done; }
    if (!internal) { ok = 1U; goto done; }
    if (!WaitForBits(&CAN1->RF0R, CAN_RF0R_FMP0, 1U)) { goto done; }
    ok = (uint8_t)(((rx->RIR & ALERT_MASK) == ALERT_ID) &&
                   ((rx->RDTR & CAN_RDT0R_DLC) == 4U) && (rx->RDLR == payload));
    CAN1->RF0R = CAN_RF0R_RFOM0;

done:
    RCC->APB1RSTR |= RCC_APB1RSTR_CAN1RST;
    RCC->APB1RSTR &= ~RCC_APB1RSTR_CAN1RST;
    RCC->APB1ENR &= ~RCC_APB1ENR_CAN1EN;
    return ok;
}

uint8_t BSP_CAN_Loopback(uint32_t payload)
{
    return SendFrame(payload, 1U);
}

uint8_t BSP_CAN_Publish(uint32_t payload)
{
    return SendFrame(payload, 0U);
}
