#include "bsp_uart_dma.h"

#define RX_RING_SIZE 256U

typedef struct {
    volatile uint8_t  buf[RX_RING_SIZE];
    volatile uint16_t head;
    volatile uint16_t tail;
    char              line[128];
    uint8_t           line_len;
} UartRxRing_t;

static UartRxRing_t g_rxConsole;
static UartRxRing_t g_rxBt;
static UartRxRing_t g_rxSim;
static uint8_t g_dmaTxBuf[256];

static void RingPush(UartRxRing_t *r, uint8_t ch)
{
    uint16_t next = (uint16_t)((r->head + 1U) & (RX_RING_SIZE - 1U));
    if (next != r->tail) {
        r->buf[r->head] = ch;
        r->head = next;
    }
}

void BSP_UART_DMA_Init(void)
{
    /* USART1: PA9 (AF PP 50MHz), PA10 (Input Floating), APB2, 115200 baud */
    GPIOA->CRH = (GPIOA->CRH & ~(0xFFUL << 4U)) | (0x4BUL << 4U);
    USART1->BRR = (APB2_CLK_HZ + 57600UL) / 115200UL;
    USART1->CR3 = USART_CR3_DMAT;
    USART1->CR1 = USART_CR1_UE | USART_CR1_TE | USART_CR1_RE | USART_CR1_RXNEIE;
    NVIC_SetPriority(USART1_IRQn, 5U);
    NVIC_EnableIRQ(USART1_IRQn);

    /* USART3: PB10 (AF PP 50MHz), PB11 (Input Floating), APB1, 115200 baud */
    GPIOB->CRH = (GPIOB->CRH & ~(0xFFUL << 8U)) | (0x4BUL << 8U);
    USART3->BRR = (APB1_CLK_HZ + 57600UL) / 115200UL;
    USART3->CR1 = USART_CR1_UE | USART_CR1_TE | USART_CR1_RE | USART_CR1_RXNEIE;
    NVIC_SetPriority(USART3_IRQn, 5U);
    NVIC_EnableIRQ(USART3_IRQn);

    /* UART4: PC10 (AF PP 50MHz), PC11 (Input Floating), APB1, 115200 baud */
    GPIOC->CRH = (GPIOC->CRH & ~(0xFFUL << 8U)) | (0x4BUL << 8U);
    UART4->BRR = (APB1_CLK_HZ + 57600UL) / 115200UL;
    UART4->CR1 = USART_CR1_UE | USART_CR1_TE | USART_CR1_RE | USART_CR1_RXNEIE;
    NVIC_SetPriority(UART4_IRQn, 4U);
    NVIC_EnableIRQ(UART4_IRQn);
}

void USART1_IRQHandler(void)
{
    while (USART1->SR & (USART_SR_RXNE | USART_SR_ORE)) {
        uint8_t ch = (uint8_t)(USART1->DR & 0xFFU);
        RingPush(&g_rxConsole, ch);
    }
}

void USART3_IRQHandler(void)
{
    while (USART3->SR & (USART_SR_RXNE | USART_SR_ORE)) {
        uint8_t ch = (uint8_t)(USART3->DR & 0xFFU);
        RingPush(&g_rxBt, ch);
    }
}

void UART4_IRQHandler(void)
{
    while (UART4->SR & (USART_SR_RXNE | USART_SR_ORE)) {
        uint8_t ch = (uint8_t)(UART4->DR & 0xFFU);
        RingPush(&g_rxSim, ch);
    }
}

static void UartPollTx(USART_TypeDef *u, const char *data, uint16_t len)
{
    uint16_t i;
    for (i = 0U; i < len; i++) {
        uint32_t guard = 4096U;
        while (((u->SR & USART_SR_TXE) == 0U) && (guard > 0U)) { guard--; }
        u->DR = (uint8_t)data[i];
    }
}

void BSP_UART_SendBytes(uint8_t port, const char *data, uint16_t len)
{
    if ((data == 0) || (len == 0U)) {
        return;
    }
    if (port == UART_PORT_CONSOLE) {
        /* Configure DMA1_Channel4 (USART1_TX) for chunked DMA transfer */
        uint16_t offset = 0U;
        while (offset < len) {
            uint16_t chunk = (uint16_t)((len - offset) > sizeof(g_dmaTxBuf) ? sizeof(g_dmaTxBuf) : (len - offset));
            uint16_t i;
            uint32_t guard = 2048U;

            for (i = 0U; i < chunk; i++) {
                g_dmaTxBuf[i] = (uint8_t)data[offset + i];
            }
            DMA1_Channel4->CCR = 0U;
            DMA1->IFCR = DMA_IFCR_CGIF4;
            DMA1_Channel4->CPAR = (uint32_t)&(USART1->DR);
            DMA1_Channel4->CMAR = (uint32_t)&g_dmaTxBuf[0];
            DMA1_Channel4->CNDTR = chunk;
            DMA1_Channel4->CCR = DMA_CCR_MINC | DMA_CCR_DIR | DMA_CCR_EN;

            while ((DMA1_Channel4->CNDTR > 0U) && (guard > 0U)) {
                guard--;
            }
            if (DMA1_Channel4->CNDTR > 0U) {
                /* Drain remaining bytes if simulator does not step UART DMA request line */
                uint16_t rem = (uint16_t)DMA1_Channel4->CNDTR;
                uint16_t sent = (uint16_t)(chunk - rem);
                DMA1_Channel4->CCR = 0U;
                UartPollTx(USART1, (const char *)&g_dmaTxBuf[sent], rem);
            }
            offset = (uint16_t)(offset + chunk);
        }
    } else if (port == UART_PORT_BT) {
        UartPollTx(USART3, data, len);
    } else if (port == UART_PORT_SIM) {
        UartPollTx(UART4, data, len);
    }
}

void BSP_UART_SendStr(uint8_t port, const char *str)
{
    uint16_t len = 0U;
    if (str == 0) { return; }
    while (str[len] != '\0') { len++; }
    BSP_UART_SendBytes(port, str, len);
}

static UartRxRing_t *GetRing(uint8_t port)
{
    if (port == UART_PORT_CONSOLE) { return &g_rxConsole; }
    if (port == UART_PORT_BT)      { return &g_rxBt; }
    return &g_rxSim;
}

uint8_t BSP_UART_ReadLine(uint8_t port, char *out_line, uint16_t max_len)
{
    UartRxRing_t *r = GetRing(port);
    USART_TypeDef *u = (port == UART_PORT_CONSOLE) ? USART1 : ((port == UART_PORT_BT) ? USART3 : UART4);

    while (u->SR & (USART_SR_RXNE | USART_SR_ORE)) {
        RingPush(r, (uint8_t)(u->DR & 0xFFU));
    }

    while (r->tail != r->head) {
        uint8_t ch = r->buf[r->tail];
        r->tail = (uint16_t)((r->tail + 1U) & (RX_RING_SIZE - 1U));

        if ((ch == '\r') || (ch == '\n')) {
            if (r->line_len > 0U) {
                uint8_t i;
                uint8_t copy_n = (r->line_len < (max_len - 1U)) ? r->line_len : (uint8_t)(max_len - 1U);
                for (i = 0U; i < copy_n; i++) {
                    out_line[i] = r->line[i];
                }
                out_line[copy_n] = '\0';
                r->line_len = 0U;
                return 1U;
            }
        } else if ((ch >= 0x20U) && (ch <= 0x7EU)) {
            if (r->line_len < (sizeof(r->line) - 1U)) {
                r->line[r->line_len++] = (char)ch;
            }
        }
    }
    return 0U;
}

char *StrAppend(char *dst, char *end, const char *src)
{
    while ((src != 0) && (*src != '\0') && (dst < end)) {
        *dst++ = *src++;
    }
    *dst = '\0';
    return dst;
}

char *StrAppendU32(char *dst, char *end, uint32_t val)
{
    char tmp[12];
    uint8_t n = 0U;
    if (val == 0U) {
        tmp[n++] = '0';
    } else {
        while (val > 0U) {
            tmp[n++] = (char)('0' + (val % 10U));
            val /= 10U;
        }
    }
    while ((n > 0U) && (dst < end)) {
        *dst++ = tmp[--n];
    }
    *dst = '\0';
    return dst;
}

char *StrAppendI32(char *dst, char *end, int32_t val)
{
    if (val < 0) {
        if (dst < end) { *dst++ = '-'; }
        return StrAppendU32(dst, end, (uint32_t)(-val));
    }
    return StrAppendU32(dst, end, (uint32_t)val);
}

char *StrAppendTenths(char *dst, char *end, int16_t tenths)
{
    int16_t abs_v = tenths;
    if (tenths < 0) {
        if (dst < end) { *dst++ = '-'; }
        abs_v = (int16_t)(-tenths);
    }
    dst = StrAppendU32(dst, end, (uint32_t)(abs_v / 10));
    if (dst < end) { *dst++ = '.'; }
    return StrAppendU32(dst, end, (uint32_t)(abs_v % 10));
}

char *StrAppendHexByte(char *dst, char *end, uint8_t b)
{
    static const char hx[] = "0123456789ABCDEF";
    if ((dst + 2) <= end) {
        *dst++ = hx[(b >> 4U) & 0x0FU];
        *dst++ = hx[b & 0x0FU];
    }
    *dst = '\0';
    return dst;
}
