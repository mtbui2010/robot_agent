








































































    def predict(self, keep_model: bool = False, **kwargs):
        """visionserve ``predict``; the model is the line's (a line without one takes the caller's).
        ``keep_model``: the caller's model wins, for a skill that asks one server for several models."""
        self._need('visions', 'predict')
        self._need_models(kwargs.get('model'))

        def one(line, client):
            own = line.get('model') and not (keep_model and kwargs.get('model'))
            return client.predict(**(dict(kwargs, model=line['model']) if own else kwargs))
        return self._call(one, 'predict')

