# Shared nets can carry the consumer's prefix. Group by the RTL writer.
def group(net):
    key = net.split('[')[0]
    if key == 'regs.code_words':
        return 0
    if key in ('core.enabled','core.divider','regs.spi_error'):
        return 1
    if key.startswith('spi.') or key in ('command','core.payload'):
        return 2
    if key in ('spi_meta','sync1','sync2','cs_n','mosi','sck','core.run','core.step'):
        return 3
    if key.startswith('core.') or key in ('captured','uio_oe','uio_out','uo_out'):
        return 4
    return 5

