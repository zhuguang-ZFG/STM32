---
title: "I2C 与 SPI"
platforms: [f407, f103, esp32]
---

# I2C 与 SPI

> 两根线连接多个器件，用地址与应答区分从机；四根线把两个移位寄存器首尾相连，每个时钟周期交换一位。EEPROM 读回要先写字地址、再用重复起始切换方向；SPI 读 ID 要假写 0xFF 把从机字节移出来。S11、S12、根书第 07/08 章与 E05/E07 都没有留下上板读数：正文把手册规则、算术推导、来源说法与待做实验分开写。

**一句话直觉**：I2C 是叫号对讲，SPI 是同步接力。

| | 相似点 | 失效点 |
| --- | --- | --- |
| 叫号 | 7 位地址拼上 R/W 才上线；ACK 与重复起始走完一次读 | 上拉不够，400 kHz 的沿爬不上去；死等忙位会把主循环卡住 |
| 接力 | SCK 边沿取样，CPOL/CPHA 定模式；发一个字节同时收一个 | NSS 软件与硬件不一致，从机会丢帧；只写不读会积到 OVR |

## 本章罗盘

- **问题**：I2C 的 START/STOP/ACK 在电平上怎么定义，为什么数据只能在 SCL 低区变？7 位地址 0x50 上线为什么变成 0xA0/0xA1，0x3C 又为什么常被写成 0x78，读 EEPROM 为什么必须用重复起始、先 STOP 再 START 会丢什么？事件与时钟一侧：F1 与 F4 的 I2C 事件寄存器都叫 SR1/SR2 吗，SB/ADDR/TXE/BTF 各在哪一位，清 ADDR 为什么必须先读 SR1 再读 SR2，CCR/TRISE 怎么从 36 MHz 与 42 MHz 算到 100 kHz 和 400 kHz？EEPROM 的页写与等待：24C02 的 8 字节页写越界后到底盖掉谁，tWR 与 ACK polling 怎么配合？SPI 一侧：移位环为什么“发即是收”，CPOL/CPHA 四种模式里 Mode 0 到底在哪个沿采样，F103 的 72 MHz 与 F407 的 84 MHz 下 BR 分频的算术值，和数据手册的 fSCK 上限怎么对上？F0/F3/L4 的 I2C 为什么不能照搬 SR1/SR2，SPI 的 NSSP 又只在哪几个系列有？最后是实验：E05 与 E07 两块板子各自该量什么，哪些数还只是来源说法？
- **交付**：能写出 7 位地址与 R/W 拼成的首字节，能把 0x50 与 0x3C 两种写法互转；能按 SR1/SR2 的事件顺序写出一次写事务和一次重复起始读事务，知道 TXE 与 BTF 的分工；能按 PCLK1 算出 F103/F407 的 CCR 与 TRISE；能按 24C02 的页内回绕算出 20 字节连写的最终落点，能用 ACK polling 等 tWR；能配出 Mode 0 的 SPI 主机，按 BR 表选 9 MHz 或 10.5 MHz，知道 F103 的 fSCK 上限是 18 MHz、F407 的 SPI1 42 MHz 只在 VDD>2.7 V 时保证，能读出 W25Q64JV-IQ/JQ 的 0xEF4017（IM/JM 是 0xEF7017）并解释 rx[0] 为什么不是厂商号；能按现象把 NACK、SDA 卡低、ADDR 不清、模式错配、OVR、BSY 提前拉 CS 分到不同的检查动作；能按目标 RM 判断 I2C 是 `SR1/SR2 + CCR/TRISE` 还是 `ISR/ICR/TIMINGR`，知道 `NSSP` 在 F0/F3/L4 的 `SPI_CR2` bit3、F1/F4 没有；能按 E05/E07 的台架留下波形、寄存器和读回记录。
- **级别**：L2 数据。证据位置：「测量与证据」与「离开检查」；读完留下 E05/E07 的波形解码、寄存器读回与读回数组。
- **旅程导航**：承接[第 15 章](./15-adc-dac-sampling.md)的电压与码值换算。本章落到 E05/E07 的波形解码、寄存器读回与读回数组判据（两板 `hardware_status` 均为 pending）；L2 从「片内模拟」进到「片外两线／四线总线」。
- **开源读法**：对照 ST 的 `HAL_I2C_Mem_Read()`，看 F103 和 F407 怎样按接收长度设置 ACK/POS、清 ADDR 和发 STOP。
- **边界**：两平台章加 ESP32 边界。F407 的 I2C1/2/3、42 MHz PCLK1、PB6/PB7 AF4、SR1/SR2 事件链与 SPL 代码来自 S11；F103 的 36 MHz PCLK1、0x801E/0x00B4、PB6/PB7 与重映射来自根书第 07 章；F1 的 BUSY 锁定按 ES096 Rev 14 §2.14.7 与 libopencm3 #1613 核对；F103/F407 的 SPI1 分频、Mode 0、W25Q64 读 ID 来自根书第 08 章与 S12；F103 的 fSCK 上限 18 MHz 与 F407 SPI1 的 42 MHz 条件按 DS5319 Rev 20 表 43、DS8626 Rev 12 表 55 核对。F103 与 F407 的 SR1/SR2 位号及清除顺序按 RM0008 第 26 章与 RM0090 第 27 章核对；F0/F3/L4 的新 I2C 换成 ISR/ICR/TIMINGR；寄存器页、SPI 的 NSSP 位与 `DR` 访问宽度见「跨平台边界」，已按三份手册的寄存器表核对。E05 的 `hardware_status` 是 pending，E07 同样是 pending，两个实验的记录表都为空；这里没有上板读数，所有“预期”都按预期写。DS5319 Rev 20 表 41/42 的 4.7 kΩ 条件与 ±2% 注、AT24C02C 的 tWR、W25Q64JV Rev K 的页越界、命令与 ID，以及 ES096 Rev 14 §2.14.7 的 F1 BUSY 锁定，已按原件核对。快速模式的 TRISE 取整见 RM0008 与 RM0090 的 `I2C_TRISE` 条目（见「读数来路表」）。
- **依据锚点**：S11（`mcu/docs/stm32/11-i2c.md`）、S12（`mcu/docs/stm32/12-spi.md`）、根书第 07 章（`docs/07-I2C总线.md`）、根书第 08 章（`docs/08-SPI总线.md`）、E05（`mcu/docs/lab/e05-i2c-eeprom.md`）、E07（`mcu/docs/lab/e07-qmi8658.md`）；[第 8 章](./08-architecture-memory-clock.md)的 PCLK1/PCLK2、[第 9 章](./09-gpio.md)的开漏与复用、[第 13 章](./13-uart-framed-protocol.md)的抓包方法、[第 14 章](./14-dma.md)的 DMA 请求映射、[第 15 章](./15-adc-dac-sampling.md)的“来源说法/待复核”写法；RM0008 与 RM0090 的 I2C 主机接收、`I2C_TRISE`，以及 RM0090 Rev 5 的 F407 I2C 基址与时钟门、`I2C_FLTR` 和 SPI1 DMA 请求表见「读数来路表」。其他规范与手册出处见 NXP UM10204 Rev 7.0、DS5319 Rev 20、AT24C02C（DS20006111A）、W25Q64JV Rev K（2021-03-10）与 ES096 Rev 14。

## 先做出来

不接板子也能完成最小胜利：把地址字节和两个平台的 CCR 各算一行。

```text
首字节 = (7 位地址 << 1) | R/W        R/W：0 写，1 读
24C02：0x50 << 1 | 0 = 0xA0（写）    0x50 << 1 | 1 = 0xA1（读）
SSD1306：0x3C << 1 = 0x78（写）      0x79（读）
标准模式：CCR = PCLK1 / (2 × SCL)    TRISE = PCLK1[MHz] + 1
快速模式：CCR = PCLK1 / (3 × SCL)    TRISE = floor(0.3 × PCLK1[MHz]) + 1
```

| 平台 | PCLK1 | 100 kHz 的 CCR | 100 kHz 的 TRISE | 400 kHz 的 CCR | 备注 |
| --- | --- | --- | --- | --- | --- |
| F103C8 | 36 MHz | 36e6/(2×100e3)=180=`0xB4` | 36+1=37 | 36e6/(3×400e3)=30；加 F/S=1、DUTY=0 得 `0x801E` | 根书第 07 章的工作点；400 kHz 的 ±2% 说法见机制 |
| F407 | 42 MHz | 42e6/(2×100e3)=210=`0xD2` | 42+1=43 | 42e6/(3×400e3)=35；加 F/S=1 得 `0x8023` | S11 只给了 100 kHz 的 210/43，400 kHz 一行是这里复算 |

24C02 的页写先押一题：从字地址 0x00 连写 20 字节，第 9 字节落在哪，最后 0x00~0x07 里各是谁？答案在机制第五节，先押再读。页大小 8 字节，低 3 位在页内回绕，这是 AT24C02 手册的规则，S11 只写了大意。

有板的人先做 E05 的最小闭环：PB6→SCL、PB7→SDA，AT24C02 的 A2/A1/A0 接地（7 位地址 0x50），写 0x5A 到字地址 0x10 再读回，串口打印 `read=0x5A PASS`。这是 E05 写的预期现象，不是这里量到的读数；E05 的 `hardware_status` 是 pending，记录表为空。

## 机制

### 一、两根线：开漏、上拉与三个控制信号

I2C 的 SDA/SCL 都是开漏：器件只能把线拉低，高电平靠上拉电阻放开后升回去。线与的意思是“有一个人拉低就是低，全放开才是高”，ACK、时钟同步和多主仲裁都由这条电气规则决定。

![I2C 总线：主机与三个从机并联到 SCL/SDA 两根开漏线，两根线各经 4.7k 上拉到 3.3V；标出 0x50/0x3C/0x68 与 4.7k/100pF≈398ns](/arch/i2c-bus.png)

三个控制信号只占 SCL 高电平期间的 SDA 跳变：

| 信号 | 条件 | 含义 |
| --- | --- | --- |
| START | SCL 高，SDA 由高落低 | 开始一次事务；重复起始也走这一条 |
| STOP | SCL 高，SDA 由低升高 | 结束一次事务，释放总线 |
| ACK | 第 9 个时钟，接收方把 SDA 拉低 | 收到了这个字节 |
| NACK | 第 9 个时钟，SDA 保持高 | 没收到，或主机读最后一字节时示意结束 |

推论是硬规则：数据位只能在 SCL 低电平期间变化。SCL 高电平期间 SDA 的任何跳变都会被硬件当成 START 或 STOP，数据会当场变成控制信号。

![I2C 起止条件与地址字节：SCL 高时 SDA 下落为 START、上升为 STOP，地址字节后跟 R/W 与 ACK](/figures/stm32-11-i2c.svg)

![I2C 一帧的逐拍动画：START、地址、ACK、数据、STOP 六站，地址 0x50、数据 0x69](/anim/i2c-timing.svg)

上拉电阻的取值不能凭感觉。I2C 的输入门限按 0.3VDD/0.7VDD 估算，RC 上升时间 `t_r ≈ 0.8473·R_p·C_b`；标准模式 t_r 上限 1000 ns，快速模式 300 ns，Cb 上限 400 pF。把公式倒过来：

| 模式 | t_r 上限 | Cb=100 pF | Cb=200 pF | Cb=400 pF |
| --- | --- | --- | --- | --- |
| 标准 100 kHz | 1000 ns | Rp ≤ 11.8 kΩ | ≤ 5.9 kΩ | ≤ 2.95 kΩ |
| 快速 400 kHz | 300 ns | Rp ≤ 3.54 kΩ | ≤ 1.77 kΩ | ≤ 0.89 kΩ |

模块自带的 10 kΩ 在 100 kHz、100 pF 下刚好够（0.8473×10k×100p = 847 ns），到 400 kHz 就不够了（847 ns > 300 ns）；4.7 kΩ 在 100 pF 下约 398 ns，仍超过 300 ns。DS5319 Rev 20 表 42 的 4.7 kΩ 列只标了 `fPCLK1=36 MHz、VDD_I2C=3.3 V` 下的 SCL 频率与 CCR（400 kHz→0x801E），没有给 Cb；Cb 与上升时间的边界在表 41：Cb≤400 pF、快速模式 tr≤300 ns。按 `0.8473·Rp·Cb` 估算，300 ns 把 4.7 kΩ 的 Cb 压到约 75 pF；所以 4.7 kΩ/400 kHz 不是无条件推荐，实验板上先量上升沿再定值。上拉越小，上升沿越陡，拉低时的灌电流也越大；1 kΩ 能把沿做陡，但不是每颗芯片都愿意吃这份电流。

时钟拉伸让从机在主机释放 SCL 后继续把它拉低，把这一拍拖长；多主机仲裁则在 SCL 为高时比较 SDA，发 1 却读到 0 的主机退出。两条规则不同：拉伸见第四节末尾，仲裁见 UM10204 Rev 7.0 §3.1.9；SCL 释放后仍低时见[失败分支](#失败分支)。

### 二、地址与方向：0x50 与 0x3C 的两种写法

7 位地址占首字节的高 7 位，最低位是 R/W：0 写、1 读。24C02 的 7 位地址是 `1010 A2 A1 A0`，A2/A1/A0 接地时是 0x50；上线是 0xA0（写）或 0xA1（读）。OLED 的 SSD1306 是 0x3C，上线是 0x78/0x79。线上首字节是 0xA0/0xA1 或 0x78/0x79。逻辑分析仪若按原始字节解码，显示这组 8 位值；若按 7 位地址加 R/W 显示，则仍写 0x50/0x3C，旁边标 Read/Write。先看工具的地址显示设置。

| 器件 | 7 位地址 | 写首字节 | 读首字节 | 备注 |
| --- | --- | --- | --- | --- |
| AT24C02 | 0x50 | 0xA0 | 0xA1 | A2/A1/A0 接地 |
| SSD1306 | 0x3C | 0x78 | 0x79 | HAL 的 DevAddress 要左移后的值 |
| MPU6050 | 0x68 | 0xD0 | 0xD1 | 上电默认睡眠，先写 PWR_MGMT_1 |
| PCF8574 | 0x20~0x27 | 0x40~0x4E | 0x41~0x4F | 低 3 位由 A2/A1/A0 决定；0x40~0x4E 只取偶数、0x41~0x4F 只取奇数，这里沿用根书第 07 章的端点简写 |

把 0x3C 原样传给 `HAL_I2C_Master_Transmit`，线上发出去的就是 0x3C，对应 7 位地址 0x1E，OLED 不会应答；这是根书第 07 章点名的第一号地址坑。HAL 的 `DevAddress` 要的是已经左移一位的值，STM32 的 SPL `I2C_Send7bitAddress()` 也要求调用方先左移、函数只补方向位；两边在这里其实是同一个约定，换库仍要先看参数定义。

10 位地址用两个字节：首字节的高 5 位是 `11110`，后面两位是地址高 2 位，第二字节是低 8 位；这里的例子都是 7 位，10 位只作为边界提一句，具体时序以 RM 为准。

### 三、事件链：SR1/SR2 逐拍

F103 与 F407 的 I2C 都用 `CR1/CR2/OAR1/OAR2/DR/SR1/SR2/CCR/TRISE`。F407 没有 `FLTR` 寄存器；RM0090 Rev 5 的 `I2C_FLTR` 条目只适用于 STM32F42xxx/F43xxx。F0/F3/L4 的新 I2C 把事件、清标志和时序拆到 `ISR/ICR/TIMINGR`，没有 `SR1/SR2` 与 `CCR/TRISE`；换系列要重写驱动，不能只改基址。下表节选自两份手册的 `I2C_SR1` 与 `I2C_SR2` 条目：

| 寄存器 | 位 | 字段 | 含义 |
| --- | --- | --- | --- |
| SR1 | 0 | `SB` | 主机已发出 START |
| SR1 | 1 | `ADDR` | 主机收到地址 ACK，或从机匹配到地址 |
| SR1 | 2 | `BTF` | 发送：数据字节已发完并收到 ACK；接收：新字节到达时 DR 仍非空 |
| SR1 | 3 | `ADD10` | 主机已发送 10 位地址的首字节 |
| SR1 | 4 | `STOPF` | 从机在应答后检测到 STOP |
| SR1 | 6 | `RXNE` | 接收时 DR 非空 |
| SR1 | 7 | `TXE` | 发送时 DR 空 |
| SR1 | 8 | `BERR` | 在不该出现的位置检测到 START 或 STOP |
| SR1 | 9 | `ARLO` | 主机丢失仲裁 |
| SR1 | 10 | `AF` | 发送方收到 NACK |
| SR1 | 12 | `PECERR` | 接收的 PEC 校验不通过 |
| SR2 | 0 | `MSL` | 1 为主机，0 为从机 |
| SR2 | 1 | `BUSY` | 1 表示外设判定总线忙 |
| SR2 | 2 | `TRA` | 1 为发送，0 为接收 |
| SR2 | 15:8 | `PEC` | `ENPEC=1` 时内部计算的 8 位包校验码 |

读 SR1 再读 SR2 会清 ADDR，即使 ADDR 在两次读取之间才置位。清从机的 STOPF 则是读 SR1 再写 CR1；主机自己发 STOP 不等 STOPF。

一次主机轮询写的顺序：

1. `CR1.START=1`，等 `SB=1`；读 SR1 再写 DR 会清 SB。
2. 写 `DR = 地址<<1 | 0`，等 `ADDR=1`；读 SR1 再读 SR2 清 ADDR。顺序反了或漏读 SR2，ADDR 一直挂着，后面的事件全部对不上。
3. 等 `TXE=1`，写第一个数据字节；每写一个字节都等一次 TXE。
4. 本例写入末字节后等 `BTF=1`，再置 `CR1.STOP=1`。`TXE` 只说明 `DR` 空了，不能确认末字节已得到 ACK。收到 NACK 时 `AF` 置位，而不是 `BTF`。主机置 `STOP` 是提交请求，硬件在当前字节结束后才发 STOP。

![I2C 事件链：SB、ADDR、TXE、BTF 各等一组状态位，事件号是 SR1 与 SR2 的位组合](/figures/stm32-11-i2c-event.svg)

SPL 的 `I2C_CheckEvent()` 把 SR1 的低 16 位和 SR2 的高 16 位拼成一个 32 位数再比对。两个事件常量可以逐位拆开：

```text
I2C_EVENT_MASTER_MODE_SELECT        = 0x00030001
  SR2 = 0x0003 -> BUSY(bit1) | MSL(bit0)
  SR1 = 0x0001 -> SB(bit0)

I2C_EVENT_MASTER_TRANSMITTER_MODE_SELECTED = 0x00070082
  SR2 = 0x0007 -> BUSY(bit1) | MSL(bit0) | TRA(bit2)
  SR1 = 0x0082 -> ADDR(bit1) | TXE(bit7)
```

等事件就是等这一串位同时成立，不是等单个标志。下面的 F407 写法把一次单字节写事务拆成同样的四步，F103 只需换头文件和 PCLK1 数值：

```c
/* F407：向 7 位地址 dev7 写一个字节；返回 0 表示成功 */
static int i2c_write_byte(uint8_t dev7, uint8_t data)
{
    uint32_t guard = 100000U;

    I2C1->CR1 |= I2C_CR1_START;                       /* 1. START */
    while (!(I2C1->SR1 & I2C_SR1_SB)) { if (!--guard) return -1; }
    I2C1->DR = (uint8_t)(dev7 << 1);                  /* 2. 地址 + 写 */
    while (!(I2C1->SR1 & I2C_SR1_ADDR)) { if (!--guard) return -2; }
    (void)I2C1->SR1; (void)I2C1->SR2;                 /*    先 SR1 后 SR2 清 ADDR */
    while (!(I2C1->SR1 & I2C_SR1_TXE)) { if (!--guard) return -3; }
    I2C1->DR = data;                                   /* 3. 数据 */
    while (!(I2C1->SR1 & I2C_SR1_BTF)) { if (!--guard) return -4; }
    I2C1->CR1 |= I2C_CR1_STOP;                        /* 4. STOP */
    return 0;
}
```

读事务多一次重复起始和一次方向切换：

| 步骤 | 主机动作 | 等什么 | 线上 |
| --- | --- | --- | --- |
| 1 | `START=1` | SB | START |
| 2 | `DR=0xA0` | ADDR；读 SR1 再读 SR2 | 地址+W，从机 ACK |
| 3 | 等 TXE，`DR=字地址` | TXE、BTF | 字地址，从机 ACK |
| 4 | `START=1`（重复起始） | SB | Sr，中间没有 STOP |
| 5 | `DR=0xA1` | ADDR=1；只读 SR1，先不清 ADDR | 地址+R，从机 ACK |
| 6 | 按接收长度分支收尾 | RXNE 或 BTF，见下表 | 数据；主机对末字节回 NACK，再发 STOP |

读方向的 `ADDR=1` 会把 SCL 保持在低电平。先确定收尾分支，再读 SR1、SR2 清 ADDR 放行。不要用会连读两者的 `I2C_CheckEvent()` 等这个标志，否则等到标志时也把它清掉了。

下表用于 F103/F407 的 7 位地址主机轮询读，以 STOP 结束。`POS=0` 时 `ACK` 控制当前字节的应答；双字节读用 `POS=1`，让关 ACK 作用到第二个字节。三字节及以上按 ST 两套 HAL 的轮询路径收尾。

| 接收长度 | 放行地址阶段 | 接收与收尾 |
| --- | --- | --- |
| 1 字节 | `POS=0`、`ACK=0`，再清 ADDR | 紧接着置 STOP，等 RXNE，读 DR |
| 2 字节（F103） | 先准备 `POS=1`、`ACK=1`；清 ADDR 后立即置 `ACK=0` | 等 BTF，置 STOP，读两次 DR |
| 2 字节（F407） | 设 `POS=1`、`ACK=0`，再清 ADDR | 等 BTF，置 STOP，读两次 DR |
| 3 字节及以上 | `POS=0`、`ACK=1`，再清 ADDR | 按 RXNE 读到剩 3 字节。等 BTF，置 `ACK=0`，读倒数第三个；再等 BTF，置 STOP，读最后两个字节 |

双字节和更长的读事务用 BTF 在收尾时停住总线：DR 和移位寄存器都已有数据，SCL 被拉低，不用追着倒数第二次 RXNE 改 ACK。软件置 `STOP` 是提交请求，线上仍是末字节的 NACK 在先，STOP 在后。下次接收前按长度重设 ACK/POS。

F103x8/B 还要守住时间窗口：清 ADDR 后，单字节要立即置 STOP，双字节要立即关 ACK。按表中 BTF 路径收两个或更多字节时，要在 STOP 真正出现在总线上之前读走倒数第二个字节，否则末字节可能错位。ST 的 F1 HAL 在关键段屏蔽中断；手写驱动须按 ES096 §2.14.1–2.14.2 保证这些时序。

![EEPROM 读回：先写字地址，再用重复起始换方向；图中省略从机 ACK，主机对末字节回 NACK 后发 STOP](/figures/stm32-11-ee-repeated-start.svg)

重复起始不只是“省一个 STOP”：它让“写字地址”和“读数据”保持在同一对 START/STOP 之间，别的主机没有插进来的机会。根书第 07 章说有些器件会在 STOP 后丢掉刚写入的寄存器地址，这是来源说法，未逐器件核对；24C02 的地址指针并不因 STOP 复位，这里的 24C02 例子按重复起始写，主要图事务不被插队。

### 四、时钟：CCR 与 TRISE 的计算

CCR 不是填目标频率，是填分频数。标准模式 `CCR = PCLK1/(2×SCL)`，快速模式 DUTY=0 时 `CCR = PCLK1/(3×SCL)`。主机的 `TRISE` 用规范给出的 SCL 上升时间上限除以 PCLK1 周期，舍掉小数再加 1。标准模式用 1000 ns，快速模式用 300 ns。`PE=0` 时才能写这个字段。

| 平台 | PCLK1 | 目标 | CCR | 寄存器值 | TRISE |
| --- | --- | --- | --- | --- | --- |
| F103C8 | 36 MHz | 100 kHz | 180 | `0x00B4` | 37 |
| F103C8 | 36 MHz | 400 kHz | 30 | `0x801E`（F/S=1，DUTY=0） | 11 |
| F407 | 42 MHz | 100 kHz | 210 | `0x00D2` | 43 |
| F407 | 42 MHz | 400 kHz | 35 | `0x8023`（F/S=1，DUTY=0） | 13 |

F103 的 0x801E 与 0x00B4 都列在 DS5319 Rev 20 表 42。F407 的 210/43 来自 S11 的 SPL 计算，400 kHz 一行按公式复算。

手册要求舍掉小数，是为了满足 `tHIGH`（SCL 高电平时间）。STM32CubeF1/F4 的 HAL 用整数运算 `(FREQ × 300) / 1000 + 1`，其中 `FREQ` 是用整数 MHz 表示的 PCLK1。写 11 或 13 不会让线上电平爬得更快；总线是否满足 300 ns 上限，还得量 SCL 上升沿。

下面以 F407 的 I2C1 为例：先开 GPIOB 的 AHB1 时钟和 I2C1 的 APB1 时钟，再配复用开漏。软件复位后在 `PE=0` 时写 `CR2/CCR/TRISE`，最后使能 I2C。换到 F103 时，GPIO 改用 CRL 配置，时序改写 `CR2=36`、`CCR=180`、`TRISE=37`：

```c
/* F407：I2C1，PB6/PB7 AF4，100 kHz，PCLK1 = 42 MHz */
RCC->AHB1ENR |= RCC_AHB1ENR_GPIOBEN;
RCC->APB1ENR |= RCC_APB1ENR_I2C1EN;

GPIOB->MODER &= ~((3U << (6 * 2)) | (3U << (7 * 2)));
GPIOB->MODER |=  ((2U << (6 * 2)) | (2U << (7 * 2)));   /* 复用 */
GPIOB->OTYPER |= (1U << 6) | (1U << 7);                  /* 开漏 */
GPIOB->OSPEEDR |= (3U << (6 * 2)) | (3U << (7 * 2));     /* 高速 */
GPIOB->PUPDR &= ~((3U << (6 * 2)) | (3U << (7 * 2)));    /* 无内部上下拉 */
GPIOB->AFR[0] &= ~((0xFU << (6 * 4)) | (0xFU << (7 * 4)));
GPIOB->AFR[0] |=  ((4U << (6 * 4)) | (4U << (7 * 4)));   /* AF4 */

I2C1->CR1 |= I2C_CR1_SWRST;                               /* 软件复位 */
I2C1->CR1 &= ~I2C_CR1_SWRST;
I2C1->CR2 = 42;                                           /* FREQ = PCLK1 MHz */
I2C1->CCR = 210;                                         /* 标准模式 100 kHz */
I2C1->TRISE = 43;                                        /* 1000 ns 上限 */
I2C1->CR1 |= I2C_CR1_PE | I2C_CR1_ACK;                   /* 使能，接收时回 ACK */
```

F103 的 GPIO 写法是 `GPIOB->CRL` 的 PB6/PB7 两个半字节都写 `0xE`（复用开漏、50 MHz），然后同样走 `SWRST → CR2 → CCR → TRISE → PE|ACK`。F1 没有 AFR，默认引脚就是 PB6/PB7；要换到 PB8/PB9 得先开 AFIO 时钟再配重映射。根书第 07 章给了 LQFP48 的脚号：PB6 第 42 脚、PB7 第 43 脚，重映射后 PB8 第 45 脚、PB9 第 46 脚。

DS5319 Rev 20 表 41 注 2 说，fPCLK1 要是 10 MHz 的整数倍才能到 400 kHz 上限；表 42 注 2 说，200 kHz 附近容差 ±5%，其他速率 ±2%，这些变化取决于外部元件精度。36 MHz 不是 10 MHz 的整数倍，所以 400 kHz 是 CCR 分频的标称值，实际容差按表 42 注 2 与板上晶振、上拉、电容核。`3×30/36e6` 正好 2.500 µs 只是 CCR 分频的算术结果，不是容差来源。

#### 时钟拉伸：SCL 被按住时，CCR 只是下限

I2C 的 SCL 是开漏线与：主机把 SCL 放高，只是停止拉低；线能不能真的变高，要看有没有从机继续拉低，以及上拉把总线电容充到 VIH 需要多久。从机若还没准备好，可以在主机释放 SCL 后继续把它拉低，这就是时钟拉伸。UM10204 Rev 7.0 §3.1.8 允许从机在需要更多时间时按住 SCL，主机必须等 SCL 实际为高才继续；这不是错误，也不是从机在“抢总线”。

主机侧怎么等，RM0008 Rev 15 §26.3.3（第 750 页）写得很具体：主机发出 SCL 上升沿后，按 `TRISE` 等待反馈；若 SCL 输入仍低，就认定从机在拉伸，高电平计数器停住，直到 SCL 被检测为高。RM0090 Rev 22 §27.3.3（第 842 页）有同一段（新版把 master/slave 改成 controller/target）。由此有三条推论：

- `CCR` 算出的高电平时间是下限，不是“到点一定翻低”的硬周期；被拉伸的那一拍总周期变长，SCL 频率降低。
- 主机不会因为从机拉伸而丢位；它只是停在高电平计数上。危险的是软件用没有上限的 `while` 等标志：从机不放、标志不来，程序就卡死。
- 拉伸期间 SCL 为低，`SR2.BUSY` 仍表示总线有通信；不要把它当成“总线已经空闲”而重发 START。

拉伸不只来自从机。F1/F4 主机在 EV5、EV6、EV9、EV8_1、EV8_2 等事件也会把 SCL 拉低，直到软件完成对应序列；读方向等 `ADDR=1` 时就是如此。调「SCL 释放后仍低」时，先确认不是本机外设还在等 ADDR/BTF，再去怀疑从机。

F4 的 `SR1.TIMEOUT` 那 25 ms 是 SMBus 模式的低电平超时，RM0090 Rev 22 第 861 页明确写“only in SMBus mode”；I2C 模式不要拿它当拉伸上限。超时应该由应用自己定：按从机手册的最坏响应时间或系统 deadline 给一个上限，超时就退出事务并走恢复流程，而不是把 `guard` 越加越大。上面 `i2c_write_byte()` 的 `guard` 就是这个意思；它是循环次数，不是时间，产品代码应换成基于 tick 的 deadline。

`CR1.NOSTRETCH` 也不是主机的解药。RM0008 第 766 页和 RM0090 Rev 22 第 856 页都把它定义为“从机模式下的时钟拉伸禁用”，只影响从机在 ADDR/BTF 置位时的行为；主机置这一位不会让另一个从机停止拉伸。把它当主机超时开关既无效，在从机侧置它还会把溢出/欠载风险带进来。

还要把时钟拉伸和 24C02 的 ACK polling 分开：tWR 期间 AT24C02 不回应地址，主机照常发时钟，第 9 拍收到 NACK（SDA 为高），它没有把 SCL 拉低。ACK polling 是 STOP 后重复 `START + 0xA0` 等 ACK；看到 NACK 应短延时重试或等 tWR，而不是等 SCL 回高。两种“从机没准备好”的表现不同，恢复动作也不同。

测量时，把探头放在从机引脚附近，触发在 SCL 下降沿，比较实际低电平宽度与 `CCR` 配置值；拉伸的低电平会明显长于编程值，而高电平仍应满足最小值。若 SCL 上升沿很慢、迟迟到不了 VIH，先按第一节的 `t_r≈0.8473·Rp·Cb` 查上拉和 Cb，不要误判成从机拉伸。逻辑分析仪若把长低电平标成 clock stretching，仍要对照从机手册确认它允许拉这么久。

### 五、24C02：页、tWR 与 ACK polling

![AT24C02C 页写与读回：8 字节页写越界会回绕；写周期内用 ACK polling 等待，单字节读先关 ACK 再清 ADDR（原理示意，非实拍）](/images/ch16-at24c02-page-wrap.png)

AT24C02C 是 2 Kbit = 256 字节，页大小 8 字节；DS20006111A 的特性页与 AC 表（第 10 页）都把 tWR 写成最大 5 ms，表里没有典型值。原稿的“典型 5 ms”把上限说成了典型值；丝印不是 C 版时，先查该版手册再定超时。7 位地址 0x50，字地址 1 字节，写一字节的事务是：

```text
START → 0xA0 → ACK → 字地址 → ACK → 数据 → ACK → STOP
```

STOP 之后器件进入内部擦写，这期间它不应答任何地址；立刻发下一笔，地址阶段就会 NACK。等它的办法有两种：按上限死等 5 ms，或者 ACK polling：STOP 后就开始循环发 `START → 0xA0`，收到 ACK 说明写完了，收到 NACK 就短延时重试；不必先等满 5 ms，超过 5 ms 仍未 ACK 再判失败：

```text
loop:
  START；等 SB
  DR = 0xA0；等 ADDR 或 AF
  ADDR -> 读 SR1 再读 SR2；STOP；器件就绪，退出
  AF   -> 写 0 清 AF；STOP；短延时后重试
```

页写的坑在“低 3 位回绕”：24C02 的页内地址是字地址的低 3 位，收到每个字节后加一，加到 8 就回到本页开头，高 5 位不动。从 0x00 连写 20 字节 b0~b19，落点是：

| 写入顺序 | 落到 | 说明 |
| --- | --- | --- |
| b0~b7 | 0x00~0x07 | 第一遍填满第 0 页 |
| b8~b15 | 0x00~0x07 | 回绕，覆盖 b0~b7 |
| b16~b19 | 0x00~0x03 | 再回绕，覆盖 b8~b11 |

最终 0x00~0x07 是 `b16 b17 b18 b19 b12 b13 b14 b15`，b0~b11 全部被盖掉。S11 写的是“第 9~20 字节盖掉第 1~12 字节附近”，大意对，精确落点按上表复算；按 8 字节对齐分批写，才能避免这层覆盖。W25Q 的页编程也以 256 字节为一页，越界行为见第六节。

![24C02 EEPROM 的 SOIC-8 封装参考图，圆点为 1 脚；这是资料参考图，不是上板证据](/images/tools/eeprom-24c02.jpg)

这张图是 E05 引用的 [Wikimedia Commons 资料图](https://commons.wikimedia.org/wiki/File:24C02_Package_(52871670499).jpg)（[CC BY-SA 2.0](https://creativecommons.org/licenses/by-sa/2.0)，作者 Cole L），不是上板证据。

读回要先写字地址再读数据，中间用重复起始：

```text
START → 0xA0 → ACK → 字地址 → ACK → Sr → 0xA1 → ACK → 数据 → NACK → STOP
```

E05 的分析仪按这条线上顺序对表：最后一个数据字节之后是主机的 NACK，再是 STOP。连续读时，主机对前面的字节回 ACK。软件何时清 ADDR、写 ACK/POS 和提交 STOP 请求，按前面的接收长度表处理。

### 六、SPI：移位环、四模式与 W25Q

SPI 四根线：SCK 管节拍，MOSI 主机出从机进，MISO 从机出主机进，CS 选中从机。主从各有一个 8 位移位寄存器，MOSI/MISO 把头尾接成环；SCK 每来一拍，两边各移出一位、移进一位，8 拍之后两个字节完成对调。发和收是同一个动作的两面，所以“只想读”也得假写一个字节去顶出从机的数据，“只想写”也得把交换回来的字节读走，否则下一次接收会溢出。移位默认 MSB 先出（LSBFIRST=0 是复位值），W25Q64 也要求 MSB-first。

![SPI 全双工移位环：主机与从机各一个 8 位移位寄存器，MOSI 与 MISO 同时移出一位、移入一位](/figures/stm32-12-spi.svg)

![SPI Mode 0 逐拍动画：CS 拉低后每个上升沿两边各采一位，主机发 0xA5 的同时收回 0x3C](/anim/spi-timing.svg)

CPOL 定空闲电平，CPHA 定第几个沿采样。四种模式不是四套协议，只是 CR1 里两位的组合：

| 模式 | CPOL | CPHA | 空闲 SCK | 采样沿 | 数据变化沿 |
| --- | --- | --- | --- | --- | --- |
| 0 | 0 | 0 | 低 | 第 1 沿（上升） | 下降沿 |
| 1 | 0 | 1 | 低 | 第 2 沿（下降） | 上升沿 |
| 2 | 1 | 0 | 高 | 第 1 沿（下降） | 上升沿 |
| 3 | 1 | 1 | 高 | 第 2 沿（上升） | 下降沿 |

Mode 0 是 CPOL=0、CPHA=0：空闲低，第一个上升沿采样，数据在下降沿变化。W25Q64、ST7789 和多数器件用 Mode 0；W25Q64 也支持 Mode 3。模式错配不会报错，症状是 MOSI 波形看着正常、从机读到的字节整体错一位，逻辑分析仪对一下空闲电平和采样沿即可定位。
![手绘板：SPI 移位环——主从各 8 位、每拍各移一位，8 拍对调两字节；四模式只是 CPOL/CPHA 两位组合；模式错配不报错，BR 没有 /3（原理示意，非实拍）](/images/ch16-spi-shift-ring.png)


![SPI 四模式：CPOL 定空闲电平、CPHA 定第几个沿采样，四格对照](/figures/stm32-12-spi-modes.svg)

SPI1 在 APB2 上，F103 是 72 MHz、F407 是 84 MHz；BR 只有 /2 到 /256 八档，没有 /3，所以 10 MHz 这种目标只能在相邻档里选。分频算术不等于数据手册允许的上限：

| BR[2:0] | 分频 | F103 72 MHz | F407 84 MHz |
| --- | --- | --- | --- |
| 000 | /2 | 36 MHz（超 fSCK 上限） | 42 MHz（VDD>2.7 V） |
| 001 | /4 | 18 MHz | 21 MHz |
| 010 | /8 | 9 MHz | 10.5 MHz |
| 011 | /16 | 4.5 MHz | 5.25 MHz |
| 100 | /32 | 2.25 MHz | 2.625 MHz |
| 101 | /64 | 1.125 MHz | 1.3125 MHz |
| 110 | /128 | 0.5625 MHz | 0.65625 MHz |
| 111 | /256 | 0.28125 MHz | 0.328125 MHz |

DS5319 Rev 20 表 43（第 70 页，原件已核）把 F103 的 fSCK 上限写成 18 MHz，主模式和从模式都一样；72 MHz 下 BR=000 的 36 MHz 只是分频算术，超出该上限，不能当额定工作点。要 18 MHz 用 BR=001（/4）。DS8626 Rev 12 表 55（第 124 页，原件已核）把 F407 的 SPI1 42 MHz 限定在 2.7 V<VDD<3.6 V；SPI1 在 1.7 V<VDD<3.6 V 档、SPI2/3 的上限是 21 MHz。

F407 的 SPI1 Mode 0 初始化如下；PA4 当软件片选：

```c
/* F407：SPI1，PA5/PA6/PA7 AF5，Mode 0，BR=010 → 10.5 MHz */
RCC->AHB1ENR |= RCC_AHB1ENR_GPIOAEN;
RCC->APB2ENR |= RCC_APB2ENR_SPI1EN;

GPIOA->MODER &= ~((3U << (5 * 2)) | (3U << (6 * 2)) | (3U << (7 * 2)));
GPIOA->MODER |=  ((2U << (5 * 2)) | (2U << (6 * 2)) | (2U << (7 * 2)));
GPIOA->AFR[0] &= ~((0xFU << (5 * 4)) | (0xFU << (6 * 4)) | (0xFU << (7 * 4)));
GPIOA->AFR[0] |=  ((5U << (5 * 4)) | (5U << (6 * 4)) | (5U << (7 * 4))); /* AF5 */
GPIOA->MODER |= (1U << (4 * 2));                     /* PA4 普通输出，做 CS */
GPIOA->BSRR = (1U << 4);                             /* CS 空闲高 */

SPI1->CR1 = SPI_CR1_MSTR | SPI_CR1_SSM | SPI_CR1_SSI | (2U << 3);
SPI1->CR2 = 0;
SPI1->CR1 |= SPI_CR1_SPE;                            /* 先配后开 */
```

`(2U << 3)` 就是 BR=010；`SSM=1`、`SSI=1` 把 NSS 引脚从内部脱钩，单主机用 GPIO 片选时不会因为外部 NSS 被拉低而触发 MODF。一次字节交换的步骤是“等 TXE、写 DR、等 RXNE、读 DR”。8 位帧按字节访问 DR 最直接：F1/F4 的 8 位帧只使用 `DR[7:0]`，写 16 位也只有低 8 位算一帧；F0/F3/L4 的 SPI 带 FIFO，8 位帧下 16 位访问会自动打包两帧，见「跨平台边界」。

```c
static uint8_t spi_xfer(uint8_t b)
{
    while (!(SPI1->SR & SPI_SR_TXE)) { }
    *(__IO uint8_t *)&SPI1->DR = b;        /* 8 位帧：按字节访问，一次一帧 */
    while (!(SPI1->SR & SPI_SR_RXNE)) { }
    return *(__IO uint8_t *)&SPI1->DR;     /* 读走，清 RXNE */
}
```

这段代码可以直接跑在 F1/F4；搬到 F0/F3/L4 时，字节访问仍是一帧，`spi_xfer()` 本身不用改。危险的是把 `DR` 的访问宽度改成 16 位：F0/F3/L4 会把高、低两个字节当成两帧连续发出去，命令或地址后多出一个 `0x00`，读 ID 就整体错位；F1/F4 则只取低 8 位，不会多发一帧。访问宽度不是“读写快一点”的优化，它参与决定帧数。

#### SPI 收尾：何时拉高 CS

本章的 F407 双线全双工主机，手写轮询在读走最后一个接收字节后，先等 `TXE=1`，再等 `BSY=0`。裸发送 DMA 的 `DMA TC` 只说明最后一项已写入 `SPI_DR`，仍要按这个顺序等。分段传输时，从写 DR 到 BSY 置位有延迟，只读到一次 `BSY=0` 不够。若还要用接收缓冲，须另外确认接收 DMA 已经搬完。

ST F4 HAL（`6ef30cf0`）的阻塞 `HAL_SPI_Transmit()` 和 `HAL_SPI_TransmitReceive()` 在完成上述等待后才成功返回 `HAL_OK`。`HAL_SPI_Transmit_DMA()` 和 `HAL_SPI_TransmitReceive_DMA()` 返回 `HAL_OK` 只表示已启动；普通模式下，成功完成回调才在这段等待之后执行。循环 DMA 的回调只标记缓冲区进度，不等 SPI 停下来。

GPIO 片选仍由应用控制：确认传输结束后，满足从机规定的 CS 保持时间再拉高。超时或错误不算传完。这里的 `SPI_SR.BSY` 表示 SPI 外设是否忙，不是下面 W25Q 状态寄存器里的内部写入 `BUSY`。

### W25Q64：读 ID 与写入边界

W25Q64 的读 ID 是链路自检：发 0x9F，再发三个 0xFF 顶出三个字节，W25Q64JV-IQ/JQ 的正确值是 `0xEF 0x40 0x17`：0xEF 是 Winbond，0x40 是存储器类型，0x17 是 64 Mbit 容量；IM/JM 尾缀的 JEDEC ID 是 `0xEF 0x70 0x17`。`rx[0]` 是发命令那 8 拍同时移进来的，不是厂商号；ID 要从 `rx[1]` 开始拼。

![手绘：W25Q64 读 ID 时 MOSI 发 9F FF FF FF，MISO 的 rx[0] 忽略，rx[1..3] 才是 EF 40 17（原理示意，非实拍）](/images/ch16-jedec-byte-lanes.png)

*四个字节共用一次连续 CS 低电平；发送命令时收到的第一字节不是厂商号。*

页编程 0x02 之前必须先发 0x06 写使能，CS 拉高后 WEL 才生效；编程/擦除期间状态寄存器 0x05 的 BUSY（bit0）为 1，只能轮询等它清零。W25Q64JV Rev K（2021-03-10）第 35 页写明：地址低 8 位不为 0 时，只要时钟数超过本页剩余长度，地址就回绕到页首；超过 256 字节同样回绕并覆盖已发数据。S12 的“不回绕、越界丢弃”不能直接套到该版本：本版跨页不会把多出的字节丢掉，而是回绕覆盖页首。其他版次或厂商的 W25Q64 以各自手册为准。代码仍按 `(addr & 0xFF) + len ≤ 256` 限制在一页内。

| 动作 | 命令 | 关键点 |
| --- | --- | --- |
| 读 JEDEC ID | 0x9F | 回 3 字节，W25Q64 是 0xEF4017 |
| 读状态 | 0x05 | BUSY=bit0，WEL=bit1 |
| 写使能 | 0x06 | 一次性令牌，CS 拉高后生效 |
| 页编程 | 0x02 | 24 位地址，页 256 字节 |
| 读数据 | 0x03 | 24 位地址，连续读 |
| 扇区擦除 | 0x20 | 4 KB 扇区 |

片选用软件 GPIO 最可控：一个逻辑事务（命令+地址+数据）包在一次 CS 低电平里，多从机各一根 CS，MISO 只在被选中时驱动，选中谁完全由软件决定。

F1/F4 的主模式硬件 NSS 输出要 `SSM=0` 且 `SSOE=1`（`SPI_CR2` bit2）：`SPE=1` 后 NSS 就拉低，保持到 SPI 关闭（`SPE=0`），整串事务是连续低电平，没有逐字节或逐帧脉冲。F1/F4 没有 NSSP 位；逐帧 NSS 脉冲是 F0/F3/L4 等较新系列才有的能力，位在 `SPI_CR2` bit3（见「跨平台边界」）。MODF 的触发条件不止“忘配 SSOE”：主模式下，`SSM=0、SSOE=0` 时 NSS 输入被拉低，或 `SSM=1、SSI=0` 时内部 NSS 为低，都会置 MODF；硬件随即清 `SPE` 和 `MSTR`，器件退回从机。恢复时先把 NSS 拉回高（`SSM=1` 时置 `SSI=1`），再读 SR、写 CR1 清 MODF；MODF 未清前，硬件不允许重新置 `SPE`/`MSTR`。单主机裸跑的标准姿势是 `SSM=1、SSI=1`，片选走 GPIO。

I2C 与 SPI 的分工可以压成一张表：

| 维度 | I2C | SPI |
| --- | --- | --- |
| 线数 | 2（SDA/SCL，均开漏上拉） | 4（SCK/MOSI/MISO/CS） |
| 寻址 | 7 位地址 + R/W，带 ACK | 无地址，靠 CS 选从机 |
| 双工 | 半双工 | 全双工 |
| 多设备 | 同一总线按地址挂 | 每从机一根 CS |
| 速率 | 100/400 kHz | 主机时钟分频；F103 的 fSCK 上限 18 MHz，F407 的 SPI1 上限 42 MHz（VDD>2.7 V） |
| 错误反馈 | ACK/NACK、AF、BERR | 无协议级 ACK，靠应用层校验 |

## 测量与证据

这里没有上板读数。S11 的 quick win 写的是“写入 0x5A 再读回”，S12 的读 ID 写的是“预期 0xEF4017”，根书第 07/08 章的动手实验是待做清单；E05 的 `hardware_status` 是 pending，E07 也是 pending，两个实验的实测记录表都为空。现有依据分四类：手册规则与原理图标称值、按公式算出的数值、来源自述与静态源码、待做的实验设计。

### 台架一：E05，AT24C02 写 0x5A 再读回（来源实验设计，记录待做）

1. 接线：AT24C02 模块的 SCL→PB6、SDA→PB7、GND 共地、3.3 V 供电；模块没有上拉时，SCL/SDA 各经 4.7 kΩ 上拉到 3.3 V。分析仪 CH0→SDA、CH1→SCL。
2. 固件：E05 的工程每次复位向字地址 0x10 写一次 0x5A，用 ACK polling 等写周期完成，串口 115200 8N1 打印 `read=0x5A PASS`。
3. 抓包：分析仪至少 1 MHz 采样（E05 的排障表要求 ≥10 倍 SCL），解码写事务 `START → 0xA0 → 0x10 → 0x5A → STOP`，再解码读事务 `START → 0xA0 → 0x10 → Sr → 0xA1 → 0x5A → NACK → STOP`。
4. 上拉对比：分别用 10 kΩ 与 1 kΩ 各抓一屏，比较 SDA 上升沿。E05 的预期是 1 kΩ 明显更陡，代价是灌电流更大；这是预期，不是这里的读数。
5. 记录：日期、板子、分析仪采样率、上拉阻值、SCL 频率、上升时间、解码字节、读回值。E05 的记录表原样为空，这里不替它填数。

![E05 接线与事务：PB6/PB7 接 AT24C02，SCL/SDA 上拉，分析仪 CH0 接 SDA、CH1 接 SCL；下方为写事务与随机读事务的字节条](/images/labs/e05-i2c-wiring.svg)

| 日期 | 板子 | 观测手段 | 上拉/设定 | 解码或读回 | 备注 |
| --- | --- | --- | --- | --- | --- |
| | | | | | |

### 台架二：E07，ESP32-S3 板载 QMI8658（边界实验，记录待做）

E07 用立创实战派 ESP32-S3 的板载 QMI8658，走一遍 I2C 传感器的 ID→配置→连读→换算。它不使用 STM32 的 I2C 外设，驱动细节见[第 31 章](../v4-platforms/31-esp32-drivers-audio.md)。

1. 接线：不用飞线。SDA=GPIO1、SCL=GPIO2，7 位地址 0x6A。V1.0.1 原理图上，SDA 经 R4、SCL 经 R6 各用 1 kΩ 拉到 3.3 V；换版先核对原理图。E07 固件另启用了片内上拉，这与板载电阻是两回事。
2. 链路自检：读 WHO_AM_I（寄存器 0x00），预期 0x05；读不到或读到 0xFF/0x00，先查地址、引脚和上拉。
3. 配置与连读：加速度 ±4g、陀螺仪 ±512 dps、输出速率 250 Hz，关闭自测试；每 100 ms 从 0x35 连读 12 字节（6 轴 × int16），换算成 g 与 dps，串口 10 Hz 打印。
4. 现象：静止平放时 Z≈1.0g、X/Y≈0；竖立时重力换轴；快速摇晃时各轴大幅波动。E07 的 `hardware_status` 是 pending，这些是预期现象，不是这里的读数。
5. 记录：日期、板子、串口输出、WHO_AM_I、三组姿态的六轴值。E07 的记录表原样为空。

![E07 读数流程与姿态：WHO_AM_I、配置、等就绪、从 0x35 连读 12 字节、换算；平放 Z 约 1g，竖立时重力换轴](/images/labs/e07-qmi8658-axes.svg)

| 日期 | 板子 | 观测手段 | 设定 | WHO_AM_I/六轴 | 备注 |
| --- | --- | --- | --- | --- | --- |
| | | | | | |

### 读数来路表

| 取证项 | 来路 | 读数或结论 | 性质 |
| --- | --- | --- | --- |
| START/STOP/ACK 的电平定义 | S11、根书第 07 章；RM0008 第 26 章与 UM10204 的通行定义转引 | SCL 高时 SDA 下落为 START、上升为 STOP；第 9 拍 SDA 低为 ACK | 手册规则 |
| 7 位地址与 R/W 拼字节 | 根书第 07 章、S11；RM0008 第 26 章 | 0x50→0xA0/0xA1；0x3C→0x78/0x79 | 手册规则/推导 |
| 24C02 容量、页大小、地址 | AT24C02C 手册 DS20006111A 第 1 页特性、§6/§6.1（第 16 页，原件已核）；S11、E05 | 256 字节、32 个 8 字节页、7 位 0x50（写首字节 0xA0） | 手册规则（原件已核） |
| 24C02 的 tWR | AT24C02C 手册 DS20006111A 第 1 页特性、第 10 页表 4-3（原件已核）；原稿称 S11 写典型 5 ms | tWR 最大 5 ms，无典型值；ACK polling 从 STOP 后开始，5 ms 是超时上限 | 手册规则（原件已核） |
| 20 字节连写的页内落点 | 这里按“低 3 位回绕、高 5 位不动”复算 | 0x00~0x07 最终为 b16 b17 b18 b19 b12 b13 b14 b15 | 推导（纠正 S11 的大意措辞） |
| 重复起始读序列 | S11、根书第 07 章、E05 | 0xA0→字地址→Sr→0xA1→数据→NACK→STOP | 手册规则/来源一致 |
| F103/F407 主机轮询读收尾 | [RM0008 Rev 15 §26.3.3（第 754–756 页）](https://raw.githubusercontent.com/Edragon/STM32_DOCS/master/datasheet/STM32F103CBT6%20Reference%20manual.pdf#page=754)、[RM0090 Rev 5 §27.3.3（第 827–829 页）](https://www.keil.com/dd/docs/datashts/st/stm32f4xx/dm00031020.pdf#page=827)、[ES096 Rev 14 §2.14.1–2.14.2（第 22–24 页）](https://kolegite.com/gitweb/?p=vmks.git;a=blob_plain;f=Datasheets/STM32/STM32F103_Datasheet_errata.pdf#page=22)；ST 的 [`HAL_I2C_Mem_Read()`（F1）](https://github.com/STMicroelectronics/stm32f1xx-hal-driver/blob/3dbdb4e288b3fd60d3d24967c1aac0d892a0f9f4/Src/stm32f1xx_hal_i2c.c#L2683-L2970)、[F4 实现](https://github.com/STMicroelectronics/stm32f4xx-hal-driver/blob/6ef30cf0ef6cc29ad518f37b9e6de89b6b815f90/Src/stm32f4xx_hal_i2c.c#L2626-L2873) | 单字节先关 ACK 再清 ADDR；双字节要区分型号；最后三字节按 HAL 的两次 BTF 收尾 | 手册、勘误和静态源码，未上板 |
| F103 的 0x801E 与 0x00B4 | DS5319 Rev 20 表 42（第 69 页，原件已核）；这里复算 | 400 kHz→0x801E；100 kHz→0x00B4；两行都在表内 | 手册规则（原件已核）+ 复算 |
| DS5319 的 4.7 kΩ 上拉 | DS5319 Rev 20 表 41（第 68 页）、表 42（第 69 页） | 表 42 未给 Cb；表 41 要求 Cb≤400 pF、快速模式 tr≤300 ns；4.7 kΩ 在 300 ns 下只到 Cb≈75 pF | 手册规则（原件已核）+ 推导 |
| 400 kHz 的 ±2% | DS5319 Rev 20 表 42 注 2（第 69 页，原件已核）；表 41 注 2 | 200 kHz 附近 ±5%，其他速率 ±2%，取决于外部元件精度；36 MHz 不是 10 MHz 整数倍 | 手册规则（原件已核） |
| F407 的 210/43 | S11 的 SPL 实算；这里复算 | 42e6/(2×100e3)=210；42+1=43 | 推导（SPL 公式互证） |
| F407 400 kHz 的 35 | 这里复算 | 42e6/(3×400e3)=35；F/S=1 → 0x8023 | 推导，未上板 |
| F407 的 I2C 基址与 RCC 时钟门 | RM0090 Rev 5 [表 2（第 67 页）](https://www.keil.com/dd/docs/datashts/st/stm32f4xx/dm00031020.pdf#page=67)、[§7.3.13（第 241–242 页）](https://www.keil.com/dd/docs/datashts/st/stm32f4xx/dm00031020.pdf#page=241)；ST 的 [CMSIS 基址](https://github.com/STMicroelectronics/cmsis-device-f4/blob/8c79dcf2f1d866d139a5d66240083ae6194b6dd1/Include/stm32f407xx.h#L956-L958)与[使能位](https://github.com/STMicroelectronics/cmsis-device-f4/blob/8c79dcf2f1d866d139a5d66240083ae6194b6dd1/Include/stm32f407xx.h#L10029-L10037) | 基址与同编号的 `I2CxEN` 配对，见「跨平台边界」；`RCC_APB1ENR` 相对 RCC 的偏移为 `0x40` | 手册规则 + 源码，非上板读数 |
| 快速模式 TRISE 的取整 | [RM0008 Rev 15 §26.6.9](https://raw.githubusercontent.com/Edragon/STM32_DOCS/master/datasheet/STM32F103CBT6%20Reference%20manual.pdf#page=776)、[RM0090 Rev 3 §25.6.9](https://dfimg.dfrobot.com/enshop/image/data/DFR0161/NEW/DM00031020RM.pdf#page=735)；ST 的 [F1 HAL](https://github.com/STMicroelectronics/stm32f1xx-hal-driver/blob/3dbdb4e288b3fd60d3d24967c1aac0d892a0f9f4/Inc/stm32f1xx_hal_i2c.h#L658-L659)、[F4 HAL](https://github.com/STMicroelectronics/stm32f4xx-hal-driver/blob/6ef30cf0ef6cc29ad518f37b9e6de89b6b815f90/Inc/stm32f4xx_hal_i2c.h#L661-L662) | 取整数部分以满足 `tHIGH`；36 MHz 写 11、42 MHz 写 13 | 手册规则 + 源码与复算（非上板读数） |
| F103/F407 的 SR1/SR2 位号与清除顺序 | [RM0008 Rev 15 §26.6.6–26.6.7（第 770–775 页）](https://raw.githubusercontent.com/Edragon/STM32_DOCS/master/datasheet/STM32F103CBT6%20Reference%20manual.pdf#page=770)、[RM0090 Rev 5 §27.6.6–27.6.7（第 843–848 页）](https://www.keil.com/dd/docs/datashts/st/stm32f4xx/dm00031020.pdf#page=843)；主机 STOP 见两份手册的 `I2C_CR1`（第 766、839 页） | ADDR：读 SR1 再读 SR2；STOPF：读 SR1 再写 CR1；`PEC` 是 `SR2[15:8]`，`PECERR` 是 `SR1[12]` | 手册规则，未上板 |
| I2C 时钟拉伸的主机侧等待 | [RM0008 Rev 15 §26.3.3（第 750 页）](https://raw.githubusercontent.com/Edragon/STM32_DOCS/master/datasheet/STM32F103CBT6%20Reference%20manual.pdf#page=750)、[图 272 注（第 752 页）](https://raw.githubusercontent.com/Edragon/STM32_DOCS/master/datasheet/STM32F103CBT6%20Reference%20manual.pdf#page=752)；[RM0090 Rev 22 §27.3.3（第 842 页）](https://www.st.com/resource/en/reference_manual/dm00031020.pdf#page=842)、[图 243 注（第 844 页）](https://www.st.com/resource/en/reference_manual/dm00031020.pdf#page=844)；UM10204 Rev 7.0 §3.1.8 | 从机释放前 SCL 保持低；主机在 TRISE 后检查 SCL，仍低则高电平计数器停到回高；EV5/EV6/EV9/EV8_1/EV8_2 也会让主机自己拉低 SCL 等软件 | 手册规则，未上板 |
| NOSTRETCH 与 25 ms 超时的作用域 | [RM0008 Rev 15 §26.6.1 CR1 bit7（第 766 页）](https://raw.githubusercontent.com/Edragon/STM32_DOCS/master/datasheet/STM32F103CBT6%20Reference%20manual.pdf#page=766)、[RM0008 Rev 15 §26.6.6 SR1 bit14（第 771 页）](https://raw.githubusercontent.com/Edragon/STM32_DOCS/master/datasheet/STM32F103CBT6%20Reference%20manual.pdf#page=771)；[RM0090 Rev 22 §27.6.1 CR1 bit7（第 856 页）](https://www.st.com/resource/en/reference_manual/dm00031020.pdf#page=856)、[RM0090 Rev 22 §27.6.6 SR1 bit14（第 861 页）](https://www.st.com/resource/en/reference_manual/dm00031020.pdf#page=861) | NOSTRETCH 仅从机模式、ADDR/BTF 时禁用拉伸；TIMEOUT 的 25 ms/10 ms 检测仅 SMBus 模式；两者都不是主机 I2C 拉伸开关 | 手册规则 |
| F103/F407 的 I2C 寄存器布局 | RM0008 第 26 章；[RM0090 Rev 5 §27.6.10（第 850 页）](https://www.keil.com/dd/docs/datashts/st/stm32f4xx/dm00031020.pdf#page=850)与 [F407 的 `I2C_TypeDef`](https://github.com/STMicroelectronics/cmsis-device-f4/blob/8c79dcf2f1d866d139a5d66240083ae6194b6dd1/Include/stm32f407xx.h#L556-L567) | F103 和 F407 都用 SR1/SR2；F407 无 `FLTR`，该手册条目只适用于 STM32F42xxx/F43xxx | 手册规则 + 源码 |
| I2C 总线恢复（Bus clear） | NXP [UM10204 Rev 7.0 §3.1.16（第 19 页）](https://www.nxp.com/docs/en/user-guide/UM10204.pdf#page=19)；[Linux v6.12 的 SCL 读回](https://github.com/torvalds/linux/blob/v6.12/drivers/i2c/i2c-core-base.c#L220-L278) | SCL 卡低走器件复位或重新上电；SDA 卡低且 SCL 能回高时补钟，九拍内若仍不释放，也走复位或重新上电 | 规范 + 源码对照，未上板 |
| F1 硬件 I2C 的 BUSY 锁定 | ES096 Rev 14 §2.14.7（F103x8/B 中密度，本地已取 PDF）；libopencm3 #1613 复现 | 模拟滤波器锁低时 BUSY 置位；SWRST/系统复位清不掉；先 GPIO 翻转解锁，再 SWRST | 手册规则（原件已核）+ 社区复现 |
| SPI 移位环与全双工 | S12、根书第 08 章；RM0008 第 25 章/RM0090 第 28 章转引 | 8 拍完成一次字节对调；只读也要假写 | 手册规则 |
| CPOL/CPHA 四模式与 Mode 0 | S12、根书第 08 章；RM0008 第 25 章/RM0090 第 28 章转引 | Mode 0 = CPOL=0、CPHA=0，第一个上升沿采样 | 手册规则 |
| F103/F407 的 BR 表与 fSCK 上限 | 根书第 08 章（72 MHz）、S12（84 MHz）；DS5319 Rev 20 表 43（第 70 页，原件已核）：fSCK 最大 18 MHz；DS8626 Rev 12 表 55（第 124 页，原件已核）：SPI1 42 MHz 仅 2.7 V<VDD<3.6 V，其余上限 21 MHz；这里复算 | 000~111 = /2…/256；F103 BR=010 是 9 MHz、BR=001 是 18 MHz；BR=000 的 36 MHz 超上限；F407 BR=010 是 10.5 MHz | 手册规则（原件已核）+ 复算 |
| F1/F4 的 SPI `DR` 8 位帧 | RM0008 Rev 15 §25.5.4（第 737 页，原件已核）；RM0090 Rev 5 §28.5.4（第 901 页，原件已核） | 8 位帧只使用 `DR[7:0]`，读回 `DR[15:8]` 为 0；16 位写也只有低 8 位算一帧 | 手册规则（原件已核） |
| F0/F3/L4 的 SPI FIFO 打包 | RM0091 Rev 10 §28.5.9（第 780 页）；RM0316 Rev 10 §30.5.9（第 974 页）；RM0394 Rev 5 §41.4.9（第 1338 页） | 8 位帧下 16 位写自动打包两帧，低字节先发；16 位读按 RXFIFO 阈值成对读；字节访问是一帧 | 手册规则（原件已核） |
| W25Q64 的 0xEF4017 | W25Q64JV Rev K 第 22 页（Manufacturer and Device Identification）；根书第 08 章、S12 | IQ/JQ 是 0xEF4017，IM/JM 是 0xEF7017；0x17 对应 64 Mbit | 手册规则（Rev K 已核） |
| W25Q 命令与 BUSY 位 | W25Q64JV Rev K 第 22–23 页指令表与 §7.1；S12、根书第 08 章 | 0x9F/0x05/0x06/0x02/0x03/0x20；BUSY=S0（bit0） | 手册规则（Rev K 已核） |
| W25Q 页越界行为 | W25Q64JV Rev K（2021-03-10）第 35 页；S12 的“不回绕”不能套到该版本 | 地址低 8 位不为 0 且时钟数超过本页剩余长度时回绕到页首；超过 256 字节覆盖已发数据 | 手册规则（Rev K 原件已核；其他版次另核） |
| STM32F407 的 SPI1 DMA 请求 | RM0090 Rev 5 [表 43（第 304 页）](https://www.keil.com/dd/docs/datashts/st/stm32f4xx/dm00031020.pdf#page=304)、[表 44（第 305 页）](https://www.keil.com/dd/docs/datashts/st/stm32f4xx/dm00031020.pdf#page=305) | DMA1 无此请求；DMA2 的 Channel 3：RX 可用 Stream0 或 Stream2，TX 可用 Stream3 或 Stream5 | 手册规则，未上板 |
| F103 的 SPI DMA 通道 | RM0008 Rev 15 表 78（第 282 页，原件已核） | SPI1_RX=DMA1 Channel 2，SPI1_TX=Channel 3；SPI2_RX=4，SPI2_TX=5 | 手册规则（原件已核） |
| F407 的 SPI 主机发送收尾 | [RM0090 Rev 5 §28.3.8–28.3.9（第 873–874 页）](https://www.keil.com/dd/docs/datashts/st/stm32f4xx/dm00031020.pdf#page=873)；ST F4 HAL 的[收尾函数](https://github.com/STMicroelectronics/stm32f4xx-hal-driver/blob/6ef30cf0ef6cc29ad518f37b9e6de89b6b815f90/Src/stm32f4xx_hal_spi.c#L3617-L3657)、[发送 DMA 回调](https://github.com/STMicroelectronics/stm32f4xx-hal-driver/blob/6ef30cf0ef6cc29ad518f37b9e6de89b6b815f90/Src/stm32f4xx_hal_spi.c#L2689-L2738)与[收发 DMA 回调](https://github.com/STMicroelectronics/stm32f4xx-hal-driver/blob/6ef30cf0ef6cc29ad518f37b9e6de89b6b815f90/Src/stm32f4xx_hal_spi.c#L2835-L2907) | 发送 DMA TC 不等于线上传完；主机收尾先等 TXE，再等 BSY；循环 DMA 不走这个收尾 | 手册和静态源码，未上板 |
| F407 SPI 的 OVR 清除 | [RM0090 Rev 5 §28.3.10（第 876 页）](https://www.keil.com/dd/docs/datashts/st/stm32f4xx/dm00031020.pdf#page=876)；ST F4 HAL 的 [`__HAL_SPI_CLEAR_OVRFLAG`](https://github.com/STMicroelectronics/stm32f4xx-hal-driver/blob/6ef30cf0ef6cc29ad518f37b9e6de89b6b815f90/Inc/stm32f4xx_hal_spi.h#L430-L436) | 先读 DR，再读 SR | 手册和静态源码，未上板 |
| F1/F4 的硬件 NSS 与 MODF | [RM0008 Rev 15 §25.3.1（第 693–694 页）](https://raw.githubusercontent.com/Edragon/STM32_DOCS/master/datasheet/STM32F103CBT6%20Reference%20manual.pdf#page=693)、[§25.3.10（第 712 页）](https://raw.githubusercontent.com/Edragon/STM32_DOCS/master/datasheet/STM32F103CBT6%20Reference%20manual.pdf#page=712)、[§25.5.2 SSOE（第 735 页）](https://raw.githubusercontent.com/Edragon/STM32_DOCS/master/datasheet/STM32F103CBT6%20Reference%20manual.pdf#page=735)；[RM0090 Rev 5 §28.3.1（第 855–856 页）](https://www.keil.com/dd/docs/datashts/st/stm32f4xx/dm00031020.pdf#page=855)、[§28.3.10（第 876 页）](https://www.keil.com/dd/docs/datashts/st/stm32f4xx/dm00031020.pdf#page=876)、[§28.5.2 SSOE（第 899 页）](https://www.keil.com/dd/docs/datashts/st/stm32f4xx/dm00031020.pdf#page=899) | `SSM=0、SSOE=1`：NSS 从 `SPE=1` 起保持低到关闭；MODF 清 `SPE`/`MSTR`，恢复要 NSS 回高→读 SR→写 CR1 | 手册规则（已核） |
| F1/F4 的 SPI MODF 勘误 | [ES096 Rev 14 §2.15（p28–29）](https://www.st.com/resource/en/errata_sheet/es096-stm32f101x8b-stm32f102x8b-and-stm32f103x8b-mediumdensity-device-limitations-stmicroelectronics.pdf)、[ES0182 Rev 13 §2.6（p25–27）](https://www.st.com/resource/en/errata_sheet/es0182-stm32f405407xx-and-stm32f415417xx-device-errata-stmicroelectronics.pdf) | 两份勘误均无 MODF 专项条目；SPI 条目集中在 CRC、延迟 SCK 反馈与从机 BSY，未发现与 MODF 恢复顺序冲突的内容 | 勘误表已核（Rev 14 / Rev 13） |
| F0/F3/L4 的 I2C 寄存器分水岭 | [RM0091 Rev 10 §26.7（TIMINGR p691、ISR p693、ICR p695）](https://www.st.com/resource/en/reference_manual/dm00031936.pdf)、[RM0316 Rev 10 §28.9（p886/888/890）](https://www.st.com/resource/en/reference_manual/dm00043574.pdf)、[RM0394 Rev 5 §38.9（p1207/1209/1211）](https://www.st.com/resource/en/reference_manual/rm0394.pdf) | 三系列都没有 `SR1/SR2` 与 `CCR/TRISE`；事件/清标志/时序改用 `ISR/ICR/TIMINGR` | 手册规则 / 原始已核 |
| F0/F3/L4 的 SPI NSSP | RM0091 Rev 10 §28.9.2 p816–817；RM0316 Rev 10 §30.9.2 p1010–1011；RM0394 Rev 5 §41.6.2 p1354–1355 | `NSSP` 在 `SPI_CR2` bit3，仅主模式、`CPHA=0`、`FRF=0` 时有效，且只能在 `SPE=0` 时改；F1/F4 无此位；RM0091 Rev 10 p777 初始化步骤把 `CPHA` 拼成 `CHPA`，按 p790 功能段与 p816 寄存器表配 `CPHA=0` | 手册规则 / 原始已核 |
| E05 的读数 | E05 | `hardware_status: pending`，记录表为空 | 待做实验 |
| E07 的板载 I2C 上拉 | 立创实战派 ESP32-S3 V1.0.1 [原理图第 1 页](https://wiki.lckfb.com/storage/images/zh-hans/szpi-esp32s3/open-source-hardware/index/index_20241021_093556.png)的 I2C 区、[工程 BOM](https://oshwhub.com/li-chuang-kai-fa-ban/li-chuang-shi-zhan-pai-esp32-s3-kai-fa-ban#2) | SDA（GPIO1）的 R4、SCL（GPIO2）的 R6 各为 1 kΩ，接 3.3 V | 原理图标称，非上板读数 |
| E07 的读数 | E07 | `hardware_status: pending`，记录表为空；WHO_AM_I 0x05 与 Z≈1g 是预期 | 待做实验 |

手册、原理图、源码与算术不能代替板上读数：算术能证明 0x50<<1=0xA0，不能证明某块板上的 AT24C02 真的回了 ACK；位定义能证明清 ADDR 要读 SR1 再读 SR2，不能证明波形上第 9 拍真的是低。要补上后者，得按 E05/E07 的台架留下分析仪解码、寄存器读回和读回数组。

测验以 MCU 书的 `s11-i2c` 与 `s12-spi` 为底，I2C 状态位、SPI 收尾与 F103 的 fSCK 上限题按手册和源码订正。题解里的“实测”仍不是上板记录。

<QuizBank chapter="s11-i2c" />

<QuizBank chapter="s12-spi" />

## 失败分支

| 现象 | 原因 | 区分证据 | 下一动作 |
| --- | --- | --- | --- |
| 全 NACK，分析仪第 9 拍一直是高 | 地址错、没上拉、从机没供电，或 7 位/8 位写法混了 | 看首字节是 0xA0/0xA1 还是 0x50；量 SDA/SCL 空闲高电平；换一个已知地址扫总线 | 先确认上拉与供电，再按 7 位地址左移重算首字节 |
| 0x3C 发出去没有 ACK | 把 7 位地址原样当成 8 位首字节 | 线上首字节是 0x3C 时，7 位地址实际成了 0x1E | 写 0x3C<<1=0x78；读方向 0x79 |
| `ADDR` 清不掉，或短读多收一个字节 | 漏了 SR1→SR2 清除，或太早放行读地址 | 查第一次读 SR2 的位置：没按顺序读，还是被 `I2C_CheckEvent()` 提前读了 | 只读 SR1 等 ADDR 置位，再按接收长度表安排 ACK/POS 与清 ADDR 的顺序 |
| 主机写入末字节后等不到 BTF | 从机回了 NACK，或传输尚未完成 | 查 `SR1.AF`，用分析仪核对末字节的应答位 | `AF=1` 时按 NACK 结束事务，不再等 BTF；无 AF 时带超时等 BTF |
| 读回 0xFF 或旧数据 | 写周期没等够，或读事务中间多了 STOP | 看 STOP 后是否立刻发下一笔；读事务里有没有 Sr | 加 ACK polling 或等 tWR；读用重复起始 |
| 连写 20 字节后前几个字节变了 | 24C02 页内回绕，超过 8 字节覆盖页首 | 读回 0x00~0x07，对照写入顺序 | 按 8 字节对齐分批写，每页后等 tWR |
| SCL 频率不是 100/400 kHz | CCR 按错的 PCLK1 算，或 FREQ 没填 | 读 CR2 的 FREQ 与 CCR；量 SCL 周期 | 按实际 PCLK1 重算，F103 36 MHz、F407 42 MHz |
| 400 kHz 下偶发 NACK | 上拉太大、上升沿超过 300 ns，或 Cb 太大 | 量上升沿与 Cb；换小上拉后是否好转 | 按 t_r≈0.8473·Rp·Cb 重选上拉，或降回 100 kHz |
| SDA 卡低、SCL 能回高 | 从机可能还在等未完成事务的时钟 | 主机释放两线后，SCL 为高，SDA 仍低 | 用开漏 GPIO 补最多 9 拍，SDA 释放后再发 STOP；九拍后仍低则复位器件或断电重上电 |
| SCL 释放后仍低 | 从机正在拉伸，或器件/接线把 SCL 钳低；也可能是本机还在等 ADDR/BTF | 先确认主机已停止拉低、软件不在等标志；量 SCL 是否最终回高。I2C 模式没有 25 ms 硬件超时，那是 SMBus | 在应用 deadline 内等拉伸结束；超时后不补脉冲，查供电、复位、上拉，按「I2C 总线恢复」处理 |
| F1 上 I2C 一直报 BUSY，但两线空闲 | ES096 §2.14.7：模拟滤波器可能在上电复位或 ESD 后锁在低电平 | 空闲时 SCL、SDA 都为高，SWRST 后 BUSY 仍为 1 | 核对下方「F1 的 BUSY 锁定」的勘误，不走 Bus clear |
| 多主同时发，数据错 | 仲裁丢失后没有重新发起 | 读 SR1 的 ARLO；总线是否被别的机器占着 | 仲裁丢失是正常机制，按 ARLO 处理并重试 |
| SPI 读回全 0xFF | 没有器件驱动 MISO，CS 没选中，或 MISO 断线 | 量 CS 是否在整个事务期间为低；MISO 是否悬空 | 查 CS 接线与片选逻辑；全 0xFF 先别降速 |
| SPI 读回全 0x00 | MOSI/MISO 接反，或 CPOL/CPHA 错 | 对调 MOSI/MISO 试；对空闲电平与采样沿 | 按器件手册改模式，Mode 0 是 CPOL=0、CPHA=0 |
| 读 ID 整体错一位 | CPHA 配成第二沿，或模式与器件不符 | 逻辑分析仪看第一个采样沿的位置 | 改 CPHA；W25Q64 用 Mode 0 或 Mode 3 |
| 两条命令粘成一条 | CS 一直没有拉高 | 看 CS 在两条命令之间是否有上升沿 | 每笔事务确认 SPI 发完后，按器件时序拉高 CS |
| 最后一字节被掐断 | 把 TXE 或裸发送 DMA TC 当作线上已传完，提前拉高 GPIO CS | 看 CS 上升沿是否早于最后一个 SCK 沿，或不满足从机的 CS 保持时间 | 手写驱动先等 TXE=1，再等 BSY=0；用 HAL 时等对应路径成功收尾，再按器件时序拉高 CS |
| SPI 时钟按分频算术配到 36 MHz，读回偶发错位 | F103 的 BR=000 超出 DS5319 表 43 的 fSCK 上限 18 MHz | 降到 BR=001 后是否消失；实测 SCK 频率 | 改用 18 MHz 或更低；要更高只能换系列 |
| 只写不读，之后收不到数据 | 接收溢出 OVR | 读 SR 的 OVR；代码是否每次写 DR 都读 DR | 收发成对；读 DR 再读 SR 清 OVR |
| SPI 命令后多出 `0x00`，ID 或数据整体错位 | F0/F3/L4 的 SPI 带 FIFO，8 位帧下 16 位写 `DR` 会一次压入两帧，高字节也发出去 | 数 CS 低电平期间的 SCK 拍数；把 `DR` 改回字节访问后是否恢复 | 8 位帧按字节访问；要打包就成对写，并单独处理末尾奇数字节 |
| 多从机时两个器件同时说话 | 两个 CS 同时为低 | 看两根 CS 的电平 | 一次只拉低一个 CS；MISO 未被选中时应高阻 |
| 主模式突然不发了，SPE/MSTR 被清 | `SSM=0、SSOE=0` 时 NSS 输入被拉低，或 `SSM=1、SSI=0` 时内部 NSS 为低，触发 MODF | 读 SR 的 MODF 与 CR1 的 SPE/MSTR | 先让 NSS 回高（`SSM=1` 时置 `SSI=1`），读 SR 再写 CR1 清 MODF，之后才能重置 SPE/MSTR；单主机用 SSM=1、SSI=1，片选走 GPIO |
| 换到 F0/F3/L4 后 I2C 事件位对不上，或 SPI 没有逐帧 NSS 脉冲 | 沿用了 F1/F4 的 `SR1/SR2`、`CCR/TRISE`；`NSSP` 在 F1/F4 不存在，或在 `CPHA=1`/TI 模式下置了也不生效 | 对照「跨平台边界」的寄存器表与对应 RM（§26.7/§28.9/§38.9） | 按目标系列重写初始化和事件分支，不能只改基址 |
| W25Q 写不进去或页首数据被改 | 没发 0x06 写使能，或跨页写触发回绕覆盖（W25Q64JV Rev K） | 读状态寄存器 WEL/BUSY；地址低 8 位加长度是否超过 256；页首字节是否变成后发数据 | 每次编程前发 WREN；按页对齐，单页不超过 256 字节 |
| QMI8658 的 WHO_AM_I 读到 0xFF/0x00 | ESP32 侧地址、GPIO 或上拉不对 | 核对 0x6A、GPIO1/GPIO2；量总线电平 | 查板卡原理图与 IDF 配置；细节归[第 31 章](../v4-platforms/31-esp32-drivers-audio.md) |

### I2C 总线恢复

确认没有别的主机在传输，停用本机 I2C 外设，再用开漏 GPIO 释放两线。只有 SDA 仍低而 SCL 能回高才补钟：每拍先拉低 SCL，再释放，确认 SCL 回高后检查 SDA。SDA 一旦释放就停止补钟。如果某拍释放 SCL 后等不到它回高，或补满 9 拍后 SDA 仍低，就中止，不用推挽强拉高电平。排除接线和供电故障后，优先硬件复位器件；没有复位脚则断电重上电。

两线都能释放后才发 STOP：在 SCL 低时拉低 SDA，释放 SCL 并确认它回高，再释放 SDA。确认两线都回高后交还 I2C 外设。总线恢复空闲，不代表被中断的写入已经成功。

### F1 的 BUSY 锁定：ES096 §2.14.7

这不是软件清序问题。ES096 Rev 14 §2.14.7 说，I2C 引脚里的模拟滤波器可能在上电复位或 ESD 后锁在低电平：SCL、SDA 线上量到高，滤波器输出却是低，BUSY 因此置位，START 发不出去。此时 SWRST 和系统复位都压不住 BUSY：复位释放后它立刻又置位，因为滤波器输出还没解锁。

勘误给的 15 步压成四段：

1. 清 PE，停掉 I2C 外设。
2. 把 SCL、SDA 切成通用开漏输出并写 1，读 IDR 确认两脚都为高；再依次拉低 SDA、拉低 SCL、拉高 SCL、拉高 SDA，每步读 IDR 核对电平。这一步强制一次跳变，让滤波器重新采样。
3. 两脚切回复用开漏；置 SWRST 再清 SWRST。
4. 置 PE，重新初始化 I2C。

[libopencm3 #1613](https://github.com/libopencm3/libopencm3/issues/1613) 记录了 F103C8T6 上的相同症状。报告者试过社区给的三步（切开漏、补脉冲、查 BUSY），但未能恢复。两线空闲却仍报 BUSY 时，按勘误处理滤波器，不能用 SDA 卡低时的补钟代替。

## 跨平台边界

F407 的 I2C1/2/3 都在 APB1。基址决定访问哪个实例；开时钟时要置同编号的使能位。

| 实例 | 基址 | `RCC_APB1ENR` 使能位 |
| --- | --- | --- |
| I2C1 | `0x40005400` | `I2C1EN`（bit 21） |
| I2C2 | `0x40005800` | `I2C2EN`（bit 22） |
| I2C3 | `0x40005C00` | `I2C3EN`（bit 23） |

本章的 168 MHz 配置下 PCLK1 为 42 MHz。100 kHz 用 CCR=210、TRISE=43；400 kHz 用 CCR=35、F/S=1、DUTY=0、TRISE=13。

I2C1 可用 PB6/PB7 或 PB8/PB9，均为 AF4。换脚时改对应的 GPIO 复用字段；换到 I2C2 或 I2C3 时，重新查该实例的引脚复用。

SPI1 在 APB2，84 MHz 下 BR=000 是 42 MHz、BR=010 是 10.5 MHz；PA4~PA7 是 AF5。STM32F407 的 `SPI1_RX` 可用 DMA2 的 Stream0 或 Stream2，`SPI1_TX` 可用 Stream3 或 Stream5，均用 Channel 3（`CHSEL=3`）。每条流只有一个 `CHSEL` 字段。如果 [USART1_RX](./14-dma.md#读数来路表) 已占 DMA2 Stream5（Channel 4），SPI1_TX 就得另选空闲的 Stream3；通道号不同也不能共用同一条流。

F103 一侧：I2C1/2 在 APB1，I2C1 基址 `0x40005400`，72 MHz 主频下 PCLK1=36 MHz，100 kHz 用 0x00B4（CCR=180、TRISE=37），400 kHz 用 0x801E（CCR=30、F/S=1、DUTY=0），TRISE=11；PB6/PB7 是复位默认，重映射到 PB8/PB9 要先开 AFIO 时钟。F1 的 GPIO 配置走 CRL/CRH，没有 AFR；事件寄存器同样是 SR1/SR2。F1 的 BUSY 锁定另有硬件路径（ES096 Rev 14 §2.14.7）：模拟滤波器锁低时 SWRST 与系统复位都清不掉，恢复序列见上一节；别与 SDA 卡低而 SCL 能回高时的 Bus clear 混用。

SPI1 在 APB2，基址 `0x40013000`；72 MHz 下 BR=001 是 18 MHz、BR=010 是 9 MHz。BR=000 的分频算术是 36 MHz，但 DS5319 Rev 20 表 43 的 fSCK 上限是 18 MHz，不能按 36 MHz 上板。PA4~PA7 是复位默认；SPI1 的 DMA 走 DMA1：RX 是 Channel 2、TX 是 Channel 3（RM0008 Rev 15 表 78，第 282 页），SPI2 是 Channel 4/5。F103C8 的 SPI/I2C 引脚分配以 DS5319 的引脚表为准，本章没有逐脚展开。

I2C 的寄存器模型在这里分叉，SPI 的 `NSSP` 也在这道分水岭上：

| 系列 | I2C 事件/时序寄存器 | 手册位置 | SPI `NSSP` | SPI `DR`/FIFO |
| --- | --- | --- | --- | --- |
| F1 | `CR1/CR2/OAR1/OAR2/DR/SR1/SR2/CCR/TRISE` | RM0008 §26.6 | 无 | 无 FIFO；8 位帧只用 `DR[7:0]` |
| F4 | 同 F1；`FLTR` 仅 F42x/F43x | RM0090 §27.6 | 无 | 同 F1 |
| F0 | `CR1/CR2/OAR1/OAR2/TIMINGR/TIMEOUTR/ISR/ICR/PECR/RXDR/TXDR` | RM0091 Rev 10 §26.7（TIMINGR p691、ISR p693、ICR p695） | 有，`SPI_CR2` bit3（p816–817） | 有 FIFO；8 位帧的 16 位访问打包两帧 |
| F3 | 同 F0 | RM0316 Rev 10 §28.9（p886/888/890） | 有，`SPI_CR2` bit3（p1010–1011） | 同 F0 |
| L4 | 同 F0 | RM0394 Rev 5 §38.9（p1207/1209/1211） | 有，`SPI_CR2` bit3（p1354–1355） | 同 F0 |

表按 RM0091 Rev 10（F05xxx）、RM0316 Rev 10（F3）、RM0394 Rev 5（L4）的寄存器表整理；具体子型号的寄存器有无以该型号对应 RM 为准。

F0/F3/L4 没有 `SR1/SR2`，也没有 `CCR/TRISE`：事件位在 `ISR`，清标志写 `ICR`，SCL 时序由 `TIMINGR` 的 `PRESC/SCLL/SCLH/SDADEL/SCLDEL` 一起决定。把 F1/F4 的 `CCR=210、TRISE=43` 原样搬过去，寄存器名先对不上；就算按偏移硬写，线上频率和建立/保持时间也不是原值。`NSSP` 只在 `SPI_CR2` bit3。它只在主模式、`CPHA=0`、非 TI 模式（`FRF=0`）时有效，且只能在 `SPE=0` 时改（RM0091 Rev 10 p816、RM0316 Rev 10 p1010、RM0394 Rev 5 p1354）；F1/F4 没有这一位，想要逐帧 NSS 脉冲只能换系列或回到 GPIO 片选。

SPI 的 `DR` 访问宽度是另一道分水岭。F1/F4 没有 FIFO，8 位帧只使用 `DR[7:0]`；写 16 位也只有低 8 位算一帧，读回 `DR[15:8]` 恒为 0。F0/F3/L4 的 SPI 带 FIFO：8 位帧下 16 位写会自动打包两帧，低字节先发；16 位读要按 RXFIFO 阈值成对读，一次弹出两帧（RM0091 Rev 10 §28.5.9 p780、RM0316 Rev 10 §30.5.9 p974、RM0394 Rev 5 §41.4.9 p1338）。按字节访问仍是一帧，所以本章的 `spi_xfer()` 搬过去能跑；把访问宽度改成 16 位才会改变帧数。

RM0091 Rev 10 的 NSSP 功能段（p790）已正确写成 `SPIx_CR2`；初始化步骤（p777）仍把 `CPHA` 拼成 `CHPA`，按 `CPHA=0` 配。NSSP 位在 `SPI_CR2` bit3（p816–817）。

ESP32 只划边界。ESP32-S3 没有 STM32 的 I2C/SPI 寄存器，I2C 走 ESP-IDF 的 `i2c_master` 驱动，SPI 走 `spi_master`；START/STOP/ACK、7 位地址、重复起始这些线上规则仍然成立，但 SR1/SR2、CCR/TRISE、CPOL/CPHA 的寄存器名一个都不要带过去。

E07 用立创实战派 ESP32-S3 的板载 QMI8658，SDA=GPIO1、SCL=GPIO2、7 位地址 0x6A，读 WHO_AM_I 0x00 预期 0x05，从 0x35 连读 12 字节；引脚与上拉按板卡原理图确认，不是 ESP32 系列通用常数。ESP32-S3 的外设与驱动框架见[第 31 章](../v4-platforms/31-esp32-drivers-audio.md)，架构与启动不在这里展开。

其它分工：DMA 的请求映射与 NDTR/半字宽度在[第 14 章](./14-dma.md)；GPIO 的开漏、复用与 BSRR 在[第 9 章](./09-gpio.md)；PCLK1/PCLK2 的时钟树在[第 8 章](./08-architecture-memory-clock.md)；抓包与仪器方法在[第 40 章](../v6-labs-projects/40-lab-method-instruments.md)；Flash 与 IAP 的页/扇区结构在[第 17 章](./17-flash-iap-ota.md)；低功耗下外设关断在[第 18 章](../v2-reliability/18-low-power.md)。

## 社区开源实现

本章的坑（ADDR 清序、BTF 前拉 STOP、ACK polling、总线死锁恢复、BSY 前拉 CS、FIFO 打包、模式配错）在开源代码里都有现成的对照位置：

| 仓库 | 文件 | 看什么 |
| --- | --- | --- |
| [STMicroelectronics/stm32f4xx-hal-driver](https://github.com/STMicroelectronics/stm32f4xx-hal-driver) | `Inc/stm32f4xx_hal_i2c.h` + `Src/stm32f4xx_hal_i2c.c` | `__HAL_I2C_CLEAR_ADDRFLAG` 按 SR1→SR2 清 ADDR；`HAL_I2C_Mem_Read()` 在 1、2 和多字节分支分别安排 ACK、POS 与清 ADDR 的顺序 |
| [STMicroelectronics/stm32f4xx-hal-driver](https://github.com/STMicroelectronics/stm32f4xx-hal-driver/tree/6ef30cf0ef6cc29ad518f37b9e6de89b6b815f90) | `Src/stm32f4xx_hal_spi.c` | 阻塞 [`HAL_SPI_TransmitReceive()`](https://github.com/STMicroelectronics/stm32f4xx-hal-driver/blob/6ef30cf0ef6cc29ad518f37b9e6de89b6b815f90/Src/stm32f4xx_hal_spi.c#L1354-L1379) 在返回前调用 `SPI_EndRxTxTransaction()`；普通 DMA 也用它，主机分支先等 TXE，再等 BSY 清零。GPIO CS 仍由应用控制 |
| [libopencm3/libopencm3](https://github.com/libopencm3/libopencm3) | `lib/stm32/common/i2c_common_v1.c` | `i2c_set_clock_frequency`（`i2c_common_v1.c:199`）/`i2c_set_ccr`（`:262`）/`i2c_send_start`（`:80`）/`i2c_send_7bit_address`（`:297`）：CCR、FREQ、地址移位全部拆成独立函数，「7 位还是 8 位首字节」在 `i2c_send_7bit_address` 的形参注释里就有答案 |
| [STMicroelectronics/STM32CubeF4](https://github.com/STMicroelectronics/STM32CubeF4) | `Projects/STM32F4-Discovery/Examples/I2C/I2C_TwoBoards_RestartComIT/Src/main.c` | 官方重复起始样例：读事务用 Sr 不落 STOP——对照「读回旧数据」分支里「读事务中间多了 STOP」的写法差别 |
| [stm32-rs/stm32f0xx-hal#130](https://github.com/stm32-rs/stm32f0xx-hal/issues/130) | issue #130 | 阻塞 `write()`/`transfer()` 返回时 BSY 仍为 1，CS 提前拉高截断尾字节；复现里的 workaround 是轮询 `SR.BSY`（0x80）后再释放 CS。与本章「先 TXE、再 BSY」一致 |
| [renode/renode#1061](https://github.com/renode/renode/issues/1061) | issue #1061（`STM32SPI.cs`） | F0/F3/L4/F7 等带 FIFO 的 SPI，8 位帧下半字访问 `DR` 要发两帧；模型每次只发一字节，F7 HAL 的 5 字节传输只剩 3 字节。说明访问宽度本身就是协议的一部分 |

`__HAL_I2C_CLEAR_ADDRFLAG` 会放行地址阶段，不能拿它轮询 ADDR；接收时要到对应分支才调用。`i2c_send_7bit_address()` 在 libopencm3 内部左移一位，HAL 则要求调用方先移位。换库时，同一个器件的地址参数也要重查。

## 离开检查

1. START、STOP、ACK 各是哪根线在什么电平下怎么跳？为什么数据只能在 SCL 低区变？
2. 7 位地址 0x50 与 0x3C 上线各是什么字节？HAL 的 DevAddress 为什么要左移？
3. 读 24C02 为什么用重复起始？单字节怎样收尾？双字节时，F103 与 F407 分别在清 ADDR 的哪一侧关 ACK？
4. 怎样分别清 ADDR 和 STOPF？发送时 TXE 和 BTF 差在哪？从机回 NACK 要查哪个标志？
5. F103 的 PCLK1 是 36 MHz，F407 是 42 MHz。两者在 100 kHz 和 400 kHz 的 CCR、TRISE 各是多少？快速模式算出小数时怎么取整？
6. 从 0x00 连写 20 字节到 24C02，0x00~0x07 最后各是谁？页写应该怎么写？
7. SPI Mode 0 的 CPOL/CPHA 各是几，采样沿是哪一个？F103 72 MHz 下 BR=010 与 BR=001 各是多少 MHz？BR=000 的 36 MHz 能直接上板吗？
8. SPI 为什么收发成对，OVR 怎么清？裸发送 DMA TC 后能否立即拉高 GPIO 片选？F407 的 USART1_RX 已占 DMA2 Stream5 时，SPI1_TX 用哪条流、哪个通道？
9. E05 与 E07 各自要留下哪些证据？E07 的 1 kΩ 是从哪里查到的？
10. F407 从 I2C1 换到 I2C2，基址和时钟使能位各改成什么？能照搬 F42x 的 `FLTR` 配置吗？
11. SDA 卡低但 SCL 能回高、SCL 释放后仍低、F103 两线空闲却报 BUSY，这三种情况分别怎么处理？

12. SPI 主机把 NSS 配成硬件输入（`SSM=0、SSOE=0`），运行中 NSS 被拉低。MODF 会改动哪些位？清标志和恢复发送的顺序是什么？

13. 把 F407 的 I2C/SPI 代码移植到 F0/F3/L4，I2C 事件寄存器和 SPI 的 `NSSP` 各要改到哪里？F1/F4 能靠置一位补出 `NSSP` 吗？

14. 从机把 SCL 拉低时主机在等什么？`CR1.NOSTRETCH` 能让主机不等吗？24C02 在 tWR 内不应答地址，和时钟拉伸有什么区别？

<details>
<summary>对照答案</summary>

1. START 是 SCL 高时 SDA 由高落低，STOP 是 SCL 高时 SDA 由低升高，ACK 是第 9 个时钟接收方把 SDA 拉低。SCL 高时 SDA 的跳变被硬件定义为 START/STOP，数据若在这时变，会被当成控制信号，帧当场报废。
2. 0x50<<1=0xA0（写）/0xA1（读）；0x3C<<1=0x78（写）/0x79（读）。HAL 的 DevAddress 要的是已经左移一位的 8 位值；把 7 位地址原样传进去，线上叫的是另一个地址（0x3C 会变成 0x1E）。
3. 重复起始让写字地址与读数据留在同一笔事务，别的主机不能插入。单字节读：`POS=0`、`ACK=0` → 清 ADDR → 置 STOP → 等 RXNE → 读 DR。双字节读两款都用 `POS=1`；F103 在清 ADDR 后立即关 ACK，F407 在清 ADDR 前关 ACK。两款均等 BTF 再置 STOP，最后读两次 DR。
4. 清 ADDR：读 SR1 再读 SR2。清从机的 STOPF：读 SR1 再写 CR1。发送时 TXE 只说明 DR 空，BTF 说明字节已发完并收到 ACK。收到 NACK 就查 AF，不等 BTF。
5. F103：100 kHz 写 CCR=180（0x00B4）、TRISE=37；400 kHz 写 0x801E（CCR=30、F/S=1、DUTY=0）、TRISE=11。F407：100 kHz 写 CCR=210（0x00D2）、TRISE=43；400 kHz 写 0x8023（CCR=35、F/S=1、DUTY=0）、TRISE=13。快速模式先舍小数再加 1，例如 `36×0.3 = 10.8`，写 `10+1 = 11`。
6. 低 3 位在页内回绕：b0~b7 填 0x00~0x07，b8~b15 又覆盖 0x00~0x07，b16~b19 覆盖 0x00~0x03。最终 0x00~0x07 是 b16 b17 b18 b19 b12 b13 b14 b15。按 8 字节对齐分批写，每页后等 tWR 或用 ACK polling。
7. Mode 0 是 CPOL=0、CPHA=0：空闲低，第一个上升沿采样，数据在下降沿变化。F103 的 SPI1 在 APB2 72 MHz，BR=010 是 /8，SCK=9 MHz；BR=001 是 /4，SCK=18 MHz。BR=000 的分频算术是 36 MHz，但 DS5319 Rev 20 表 43 的 fSCK 上限是 18 MHz，36 MHz 超出保证范围，不能当额定工作点。
8. 主机发送哑字节来产生读时钟；上一个接收字节没读走，新字节到达就会置 OVR，先读 DR 再读 SR 清除。裸发送 DMA TC 不等于线上传完：先等 TXE=1，再等 BSY=0，才按器件时序拉高 GPIO 片选。SPI1_TX 选空闲的 DMA2 Stream3、Channel 3。
9. E05 要留下写/读事务的分析仪解码、SCL 频率、SDA 上升时间、上拉阻值与读回缓冲；E07 要留下 WHO_AM_I、三组姿态的六轴值与串口记录。E07 的 1 kΩ 是 V1.0.1 原理图上每根线的上拉标称值，不是上板读数。DS5319 Rev 20 表 41/42 的 4.7 kΩ 条件与 ±2% 注、AT24C02C 的 tWR、W25Q 页越界、命令与 BUSY 位、F1 的 BUSY 锁定已按 DS5319 第 68–69 页、DS20006111A 第 10 页、Rev K 第 22–23/35 页与 ES096 §2.14.7 核对。TRISE 取整规则见 RM0008/RM0090；11 和 13 是计算值，不是读数。
10. I2C2 基址是 `0x40005800`，先置 `RCC_APB1ENR.I2C2EN`（bit 22），再按选用的 I2C2 引脚配复用。F407 没有 `FLTR` 寄存器，不能照搬。
11. SDA 卡低且 SCL 能回高：开漏补最多 9 拍，SDA 释放后发 STOP；九拍后仍低就复位器件或断电重上电。SCL 释放后仍低：先确认不是本机还在等 ADDR/BTF；I2C 模式没有 25 ms 硬件超时（那是 SMBus），按应用 deadline 等拉伸结束。超时不补脉冲，查接线、供电、上拉，再按器件条件复位或断电重上电。F103x8/B 空闲时两线都高、SWRST 后 BUSY 仍置位：核对 ES096 §2.14.7，不走 Bus clear。
12. MODF 置位，硬件清 `SPE` 和 `MSTR`，器件退回从机。恢复时先让 NSS 回高（`SSM=1` 时置 `SSI=1`），再读或写 SR、随后写 CR1 清 MODF；MODF 未清前硬件不允许重新置 `SPE`/`MSTR`，清完再按原配置使能。用 GPIO 片选时配 `SSM=1、SSI=1` 可从源头避开。

13. F0/F3/L4 没有 `SR1/SR2` 与 `CCR/TRISE`：事件位在 `ISR`，清标志写 `ICR`，时序由 `TIMINGR` 的 `PRESC/SCLL/SCLH/SDADEL/SCLDEL` 决定。`NSSP` 在 `SPI_CR2` bit3，只在主模式、`CPHA=0`、`FRF=0` 时有效，且只能在 `SPE=0` 时改；RM0091 Rev 10 的初始化步骤（p777）把 `CPHA` 拼成 `CHPA`，按 p790 功能段与 p816–817 寄存器表配。F1/F4 没有 `NSSP` 位，不能靠置一位补出逐帧脉冲。

14. 主机等 SCL 实际回高：RM0008 §26.3.3 与 RM0090 Rev 22 §27.3.3 都写明，SCL 仍低时高电平计数器停住，CCR 算出的高电平只是下限。`NOSTRETCH` 只禁用从机在 ADDR/BTF 时的拉伸，主机置它不能阻止别的从机拉伸。24C02 在 tWR 内不回应地址，主机照常发时钟并在第 9 拍收到 NACK，SCL 没有被拉低；ACK polling 靠重复 `START + 0xA0` 等 ACK，不是等 SCL 回高。

</details>

