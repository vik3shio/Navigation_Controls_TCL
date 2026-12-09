LOG = []


class Serial:
    def __init__(self, *args, **kwargs):
        pass

    def write(self, data):
        LOG.append(data.decode().strip())
